"""Authenticated API, key privacy, stateless continuity and proposal contracts."""

import ast
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import ValidationError

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import (
    DEMO_TIME,
    DEMO_TOKEN,
    synthetic_assessment,
    synthetic_context,
    synthetic_turn,
)
from mentoros_ai.contracts.assessment import AssessmentResponse
from mentoros_ai.contracts.mastery import MasteryRequest, MasteryResponse
from mentoros_ai.contracts.tutoring import TutoringRequest, TutoringResponse
from mentoros_ai.core.config import Settings
from mentoros_ai.main import create_app
from mentoros_ai.teaching.generation import TeachingGenerator

AUTH = {"Authorization": f"Bearer {DEMO_TOKEN}"}


@pytest.fixture
def client():
    app = create_app(Settings(_env_file=None, service_token=DEMO_TOKEN),
                     loader=InMemoryContextLoader([synthetic_context()]),
                     generator=TeachingGenerator(
                         FakeListChatModel(responses=["A clear synthetic tutoring response."]),
                         settings=Settings(_env_file=None), model_name="synthetic-fake",
                     ))
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def mastery_request(**patch):
    context = synthetic_context()
    values = {
        "student_id": context.student_id, "session_id": context.session_id,
        "subject_code": context.subject_code, "topic_id": context.topic_id, "topic_code": context.topic_code,
        "snapshot_version": context.snapshot_version, "request_id": uuid4(), "attempt_id": uuid4(),
        "previous_score": "0.250", "attempts_count": 4, "result": "incorrect", "difficulty": 3, "hints_used": 0,
        "attempted_at": DEMO_TIME,
    }
    return MasteryRequest(**{**values, **patch})


def test_process_health_is_public_and_database_free(client):
    assert client.get("/health").json() == {
        "status": "ok", "service": "mentoros-ai", "contract_version": "1",
    }


@pytest.mark.parametrize("path", [
    "/internal/v1/tutoring/decide", "/internal/v1/assessment/evaluate",
    "/internal/v1/mastery/calculate", "/internal/v1/misconceptions/analyze",
    "/internal/v1/tutoring/generate", "/openapi.json", "/docs",
])
def test_anonymous_and_wrong_tokens_denied_before_parsing(client, path):
    for headers in ({}, {"Authorization": "Bearer wrong"}):
        response = client.post(path, content="private malformed body", headers=headers)
        assert response.status_code == 401
        assert "private" not in response.text


def test_tutoring_loaded_and_inline_context_and_restart(client):
    request = synthetic_turn()
    response = client.post("/internal/v1/tutoring/decide", json=request.model_dump(mode="json"), headers=AUTH)
    assert response.status_code == 200, response.text
    result = TutoringResponse.model_validate_json(response.content)
    assert result.decision.action == "explain" and result.persistence == "not_committed"
    assert result.request_id == request.request_id and result.snapshot_version == request.snapshot_version
    # No graph state cache: an independent app reconstructs the same decision from supplied context.
    app = create_app(Settings(_env_file=None, service_token=DEMO_TOKEN))
    with TestClient(app) as restarted:
        inline = restarted.post("/internal/v1/tutoring/decide",
                                json=synthetic_turn(inline=True).model_dump(mode="json"), headers=AUTH)
        assert inline.status_code == 200 and inline.json()["decision"] == response.json()["decision"]


@pytest.mark.parametrize("patch", [
    {"student_id": str(uuid4())}, {"session_id": str(uuid4())},
    {"snapshot_version": "stale"}, {"active_exercise_id": str(uuid4())},
])
def test_inline_context_must_match_request_scope(client, patch):
    payload = synthetic_turn(inline=True).model_dump(mode="json")
    active_exercise = str(uuid4())
    payload["active_exercise_id"] = active_exercise
    payload["context"]["active_exercise_id"] = active_exercise
    payload["requested_action"] = "hint"
    payload.update(patch)
    response = client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH)
    assert response.status_code == 403


def test_numeric_question_does_not_evaluate_and_answer_requires_trusted_input(client):
    payload = synthetic_turn().model_dump(mode="json")
    payload["student_message"] = "42"
    response = client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH)
    assert response.json()["route"] == "conversation"
    payload["intent"] = "answer"
    response = client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH)
    assert response.json()["decision"]["status"] == "missing_active_exercise"


def test_answer_graph_path_uses_transient_key_and_returns_public_result(client, caplog):
    assessment = synthetic_assessment()
    context = synthetic_context().model_copy(update={"active_exercise_id": assessment.exercise_id})
    request = TutoringRequest(**{
        **synthetic_turn(context, inline=True).model_dump(), "intent": "answer",
        "student_message": assessment.answer, "request_id": assessment.request_id,
        "assessment_input": assessment,
    })
    response = client.post("/internal/v1/tutoring/decide", json=request.model_dump(mode="json"), headers=AUTH)
    assert response.status_code == 200, response.text
    result = TutoringResponse.model_validate_json(response.content)
    assert result.route == "answer" and result.decision.status == "evaluated"
    assert result.assessment.public_result.result == "incorrect"
    assert "reference_expression" not in response.text and "5/6" not in response.text
    assert "5/6" not in caplog.text and "2/5" not in caplog.text
    assert "misconception_codes" not in result.assessment.public_result.model_dump()


def test_internal_assessment_replay_is_a_repeatable_calculation_not_a_write(client):
    request = synthetic_assessment()
    responses = [client.post("/internal/v1/assessment/evaluate", json=request.model_dump(mode="json"),
                             headers=AUTH) for _ in range(2)]
    assert all(response.status_code == 200 for response in responses)
    assert responses[0].json() == responses[1].json()
    result = AssessmentResponse.model_validate_json(responses[0].content)
    assert result.internal_evaluation.misconception_codes
    assert result.event_proposals[0].idempotency_key == f"attempt_evaluated:{request.attempt_id}"


@pytest.mark.parametrize("patch", [
    {"reference_expression": "private.key"}, {"answer": "x" * 257},
    {"private_key": "sensitive-value"}, {"rules": {"error_patterns": [
        {"code": "unknown", "expression": "1"},
    ]}},
])
def test_rejected_assessment_never_echoes_keys_or_input(client, patch, caplog):
    payload = {**synthetic_assessment().model_dump(mode="json"), **patch}
    response = client.post("/internal/v1/assessment/evaluate", json=payload, headers=AUTH)
    assert response.status_code == 422
    for secret in ["private.key", "sensitive-value", "5/6", "2/5"]:
        assert secret not in response.text and secret not in caplog.text


def test_mastery_is_exact_pure_and_ambiguous_does_not_increment(client):
    request = mastery_request()
    response = client.post("/internal/v1/mastery/calculate", json=request.model_dump(mode="json"), headers=AUTH)
    assert response.status_code == 200
    result = MasteryResponse.model_validate_json(response.content)
    assert str(result.calculation.new_score) == "0.220" and result.attempts_count_after == 5
    assert result.policy_version == "heuristic-v1" and result.persistence == "not_committed"
    ambiguous = mastery_request(result="ambiguous")
    result = client.post("/internal/v1/mastery/calculate", json=ambiguous.model_dump(mode="json"), headers=AUTH).json()
    assert result["attempts_count_after"] == 4 and result["last_attempt_at_after"] is None
    # The calculation has not changed the context adapter's mastery.
    assert client.post("/internal/v1/tutoring/decide", json=synthetic_turn().model_dump(mode="json"),
                       headers=AUTH).json()["decision"]["action"] == "explain"


def test_body_limit_unknown_fields_and_primitive_types(client):
    response = client.post("/internal/v1/mastery/calculate", content="x" * 262145, headers=AUTH)
    assert response.status_code == 413
    with pytest.raises(ValidationError):
        mastery_request(hints_used=True)
    with pytest.raises(ValidationError):
        mastery_request(attempted_at="2026-11-30T12:00:00")
    payload = synthetic_turn().model_dump(mode="json")
    payload["contract_version"] = "2"
    assert client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH).status_code == 422


def test_openapi_security_schema_and_generation_endpoint(client):
    from openapi_spec_validator import validate

    response = client.get("/openapi.json", headers=AUTH)
    schema = response.json()
    validate(schema)
    assert schema["openapi"].startswith("3.1")
    assert schema["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"
    for path, methods in schema["paths"].items():
        if path.startswith("/internal/"):
            assert methods["post"]["security"] == [{"HTTPBearer": []}]
    payload = synthetic_turn(inline=True).model_dump(mode="json")
    response = client.post("/internal/v1/tutoring/generate", json=payload, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["teaching_response"]["generation_status"] in {
        "generated", "fallback", "unavailable",
    }
    trace = str(uuid4())
    response = client.get("/health", headers={"X-Request-ID": trace})
    assert response.headers["X-Request-ID"] == trace and response.headers["Cache-Control"] == "no-store"


def test_no_orm_imports_in_installable_ai_tree():
    root = Path(__file__).resolve().parents[1]
    forbidden = {"mentoros", "sqlalchemy", "alembic", "asyncpg", "psycopg"}
    for path in (root / "src/mentoros_ai").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [item.name for item in node.names] if isinstance(node, ast.Import) else (
                [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            )
            assert not any(name.split(".")[0] in forbidden for name in names), path


def test_new_process_imports_app_without_backend_or_database():
    outcome = subprocess.run([
        sys.executable, "-c", ("from mentoros_ai.main import app; import sys; "
        "assert not any(x in sys.modules for x in ['sqlalchemy', 'psycopg', 'asyncpg']); "
        "print(app.title)"),
    ], capture_output=True, text=True, timeout=20, check=True)
    assert "MentorOS AI internal API" in outcome.stdout


def test_unknown_intent_and_blank_message(client):
    payload = synthetic_turn().model_dump(mode="json")
    payload["intent"] = "unexpected"
    result = client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH)
    assert result.json()["decision"]["status"] == "unsupported_intent"
    payload["student_message"] = "   "
    assert client.post("/internal/v1/tutoring/decide", json=payload, headers=AUTH).status_code == 422


def test_backend_failure_propagates_and_unexpected_exceptions_are_not_logged(caplog):
    from mentoros_ai.core.exceptions import BackendUnavailableError

    class FailedLoader:
        async def load(self, request):
            raise BackendUnavailableError("private backend payload")

    settings = Settings(_env_file=None, service_token=DEMO_TOKEN)
    with TestClient(create_app(settings, loader=FailedLoader()), raise_server_exceptions=False) as client:
        response = client.post("/internal/v1/tutoring/decide", json=synthetic_turn().model_dump(mode="json"), headers=AUTH)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "backend_unavailable"

    class CrashedEvaluator:
        async def evaluate(self, *args):
            raise RuntimeError("private reference_expression secret-key")

    with TestClient(create_app(settings, evaluator=CrashedEvaluator()), raise_server_exceptions=False) as client:
        response = client.post("/internal/v1/assessment/evaluate", json=synthetic_assessment().model_dump(mode="json"), headers=AUTH)
        assert response.status_code == 500
        assert "private" not in response.text and "secret-key" not in caplog.text


def test_production_cannot_inject_mock_loader():
    settings = Settings(_env_file=None, app_env="production", backend_mode="http",
                        service_token="s" * 32, backend_token="b" * 32,
                        backend_base_url="https://backend.invalid")
    with pytest.raises(ValueError, match="synthetic"):
        create_app(settings, loader=InMemoryContextLoader())
