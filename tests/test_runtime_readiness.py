"""Operational release guards; all teaching calls are authored or disabled."""

import json
import logging
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient

from evaluation.dataset import load_dataset
from evaluation.runner import _fixture_state
from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import DEMO_TOKEN, synthetic_context, synthetic_turn
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.core.config import Settings
from mentoros_ai.core.logging import JsonFormatter, request_id_var
from mentoros_ai.llm.base import invoke_chat_model
from mentoros_ai.llm.provider import get_chat_model
from mentoros_ai.main import create_app
from mentoros_ai.teaching.generation import TeachingGenerator


def production(**patch):
    return Settings.model_validate({
        "app_env": "production", "backend_mode": "http", "service_token": "s" * 32,
        "backend_token": "b" * 32, "backend_base_url": "https://backend.invalid", **patch,
    })


def test_production_defaults_authored_and_rejects_unsafe_configuration(monkeypatch):
    for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
        monkeypatch.delenv(name, raising=False)
    assert production().teaching_mode == "authored"
    assert production(teaching_mode="disabled").teaching_mode == "disabled"
    with pytest.raises(ValueError, match="must differ"):
        production(backend_token="s" * 32)
    with pytest.raises(ValueError, match="free-form"):
        production(teaching_mode="llm")
    with pytest.raises(ValueError, match="service token"):
        production(service_token=" " * 40)
    with pytest.raises(ValueError) as exc:
        production(service_token="PRIVATE_CANARY", backend_token="OTHER_PRIVATE_CANARY")
    assert "PRIVATE_CANARY" not in str(exc.value)
    for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
        monkeypatch.setenv(name, " true ")
        with pytest.raises(ValueError, match="tracing"):
            production()
        monkeypatch.delenv(name)


def test_copied_settings_cannot_bypass_production_mode_guard():
    unsafe = production().model_copy(update={"teaching_mode": "llm"})
    with pytest.raises(ValueError, match="free-form"):
        create_app(unsafe)


def test_tracing_changed_after_settings_creation_is_rejected(monkeypatch):
    settings = production()
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    with pytest.raises(ValueError, match="tracing"):
        create_app(settings)


async def test_tracing_changed_after_service_creation_is_rejected_before_graph(monkeypatch):
    service = TutoringAgentService(InMemoryContextLoader([synthetic_context()]), MathEvaluator())
    monkeypatch.setenv("LANGCHAIN_TRACING", "true")
    with pytest.raises(ValueError, match="tracing"):
        await service.decide(synthetic_turn())


@pytest.mark.parametrize("mode,code", [("authored", "authored_safe_content"),
                                       ("disabled", "generation_disabled")])
async def test_mode_is_enforced_even_with_injected_generator(mode, code):
    context = synthetic_context()
    generator = AsyncMock()
    service = TutoringAgentService(
        InMemoryContextLoader([context]), MathEvaluator(), generator=generator,
        settings=Settings.model_validate({"app_env": "test", "teaching_mode": mode}),
    )
    result = await service.generate(synthetic_turn())
    assert result.teaching_response.fallback_code == code
    assert result.persistence == "not_committed"
    generator.generate.assert_not_called()


@pytest.mark.parametrize("mode,code", [("authored", "authored_safe_content"),
                                       ("disabled", "generation_disabled")])
async def test_direct_generator_respects_production_release_mode(mode, code):
    model = AsyncMock()
    state = _fixture_state(load_dataset()[0])
    result = await TeachingGenerator(model, settings=production(teaching_mode=mode)).generate(state)
    assert result.fallback_code == code
    model.ainvoke.assert_not_called()
    with pytest.raises(ValueError, match="construction"):
        get_chat_model(production(teaching_mode=mode))
    with pytest.raises(ValueError, match="invocation"):
        await invoke_chat_model(model, "synthetic", settings=production(teaching_mode=mode))
    model.ainvoke.assert_not_called()


def test_authored_http_envelope_and_liveness_without_model(monkeypatch):
    monkeypatch.setattr("mentoros_ai.agent.service.get_chat_model", lambda *_: pytest.fail("model call"))
    settings = Settings.model_validate({
        "app_env": "test", "teaching_mode": "authored", "service_token": DEMO_TOKEN,
    })
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/openapi.json").status_code == 401
        response = client.post("/internal/v1/tutoring/generate",
                               json=synthetic_turn(inline=True).model_dump(mode="json"),
                               headers={"Authorization": f"Bearer {DEMO_TOKEN}"})
        assert response.status_code == 200
        data = response.json()
        assert data["teaching_response"]["generation_status"] == "fallback"
        assert data["teaching_response"]["fallback_code"] == "authored_safe_content"
        assert data["teaching_response"]["model"] == "authored-fractions-v1"
        assert data["decision"]["action"] == "explain"
        assert response.headers["Cache-Control"] == "no-store"


def test_log_formatter_excludes_untrusted_message_exception_and_extras():
    canary = "SYNTHETIC_BODY_KEY_EXCEPTION_CANARY"
    error = RuntimeError(canary)
    record = logging.LogRecord(canary, logging.WARNING, "", 0, canary, (),
                               (RuntimeError, error, None))
    record.request_body = canary
    encoded = JsonFormatter().format(record)
    assert canary not in encoded
    assert json.loads(encoded)["message"] == "redacted_event"
    event = logging.LogRecord("mentoros_ai.api", logging.INFO, "", 0, "request_complete", (), None)
    event.status = 503
    event.duration_ms = 7
    token = request_id_var.set("d6485bad-7886-4bfb-a121-b09db2d509c3")
    try:
        safe = json.loads(JsonFormatter().format(event))
    finally:
        request_id_var.reset(token)
    assert safe["status"] == 503 and safe["duration_ms"] == 7
    assert safe["request_id"] == "d6485bad-7886-4bfb-a121-b09db2d509c3"


async def test_failed_startup_closes_owned_http_client(monkeypatch):
    client = AsyncMock(spec=httpx.AsyncClient)
    monkeypatch.setattr("mentoros_ai.main.httpx.AsyncClient", lambda **_: client)
    app = create_app(Settings.model_validate({"service_token": "", "app_env": "test"}))
    with pytest.raises(RuntimeError, match="SERVICE_TOKEN"):
        async with app.router.lifespan_context(app):
            pass
    client.aclose.assert_awaited_once()
