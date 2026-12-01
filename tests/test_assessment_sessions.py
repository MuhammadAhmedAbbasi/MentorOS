"""Day 6 owned assignment, answer, privacy, and atomicity integration on PostgreSQL."""

import asyncio
import json
import subprocess
import sys
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import AssessmentError, SessionNotFoundError
from mentoros.domains.assessment.evaluator import MathEvaluator
from mentoros.domains.assessment.models import Exercise, ExerciseAssignment, ExerciseAttempt
from mentoros.domains.assessment.schemas import (
    AnswerSubmission,
    AssignExercise,
    Evaluation,
    Evaluator,
)
from mentoros.domains.assessment.seed import seed_mathematics_exercises
from mentoros.domains.memory.models import MasteryUpdate, Message, StudentTopicMastery
from mentoros.domains.memory.service import SessionService
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
from mentoros.main import create_app
from tests.assessment_workers import slow_worker
from tests.test_sessions import checkpoint_values


@pytest.fixture
async def exercise_bank(memory_engine):
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        await seed_mathematics_exercises(session)
        await seed_mathematics_exercises(session)
        assert await session.scalar(select(func.count()).select_from(Exercise)) == 10


@pytest.fixture
async def assigned(application, owned_session, exercise_bank):
    student_id, session_id = owned_session
    return await application.assign(student_id, session_id, AssignExercise(topic_code="linear_equations"))


@pytest.fixture
def fake_evaluator(application):
    fake = AsyncMock(spec=Evaluator)
    fake.evaluate.return_value = Evaluation(result="correct", reason="equivalent")
    application.evaluator = fake
    return fake


def submission(assigned, answer="3", submission_id=None):
    return AnswerSubmission(
        assignment_id=assigned.assignment_id, submission_id=submission_id or uuid4(), answer=answer,
    )


async def test_server_assignment_is_idempotent_and_resumable(application, owned_session, assigned):
    student_id, session_id = owned_session
    again = await application.assign(student_id, session_id, AssignExercise(topic_code="linear_equations"))
    assert again == assigned
    assert set(assigned.model_dump()) == {
        "assignment_id", "exercise_id", "topic_code", "question_text", "difficulty",
    }
    resumed = await application.resume(student_id, session_id)
    assert resumed.active_exercise_id == assigned.exercise_id
    assert resumed.active_assignment_id == assigned.assignment_id
    assert resumed.current_topic_code == "linear_equations"
    assert [row.content for row in resumed.recent_messages] == [assigned.question_text]
    question = await application.turn(student_id, session_id, TutoringTurn(content="Could I have a hint?"))
    assert question.decision.action == "hint"


async def test_real_answer_workflow_and_no_mastery_writes(application, owned_session, assigned, memory_engine):
    student_id, session_id = owned_session
    result = await application.answer(student_id, session_id, submission(assigned, "x = 3"))
    assert result.result == "correct" and result.reason == "equivalent"
    async with AsyncSession(memory_engine) as session:
        attempt = await session.get(ExerciseAttempt, result.attempt_id)
        assert attempt.student_answer == "x = 3" and attempt.exercise_id == assigned.exercise_id
        assert attempt.hints_used == 0
        assert await session.scalar(select(func.count()).select_from(StudentTopicMastery)) == 0
        assert await session.scalar(select(func.count()).select_from(MasteryUpdate)) == 0
    resumed = await application.resume(student_id, session_id)
    assert resumed.active_exercise_id is None
    assert [row.role for row in resumed.recent_messages] == ["assistant", "student"]
    saved = await checkpoint_values(memory_engine, student_id, session_id)
    assert saved["assessment"] == result
    assert saved["student_message"] is None and saved["context"] is None
    assert saved["decision"].status == "evaluated"


@pytest.mark.parametrize("result, reason", [("incorrect", "not_equivalent"), ("ambiguous", "unsupported_input")])
async def test_incorrect_and_ambiguous_attempts(application, owned_session, assigned, fake_evaluator, result, reason):
    student_id, session_id = owned_session
    fake_evaluator.evaluate.return_value = Evaluation(result=result, reason=reason)
    outcome = await application.answer(student_id, session_id, submission(assigned, "unsupported response"))
    assert outcome.result == result
    resumed = await application.resume(student_id, session_id)
    assert (resumed.active_exercise_id is not None) == (result == "ambiguous")
    if result == "ambiguous":
        fake_evaluator.evaluate.return_value = Evaluation(result="correct", reason="equivalent")
        retry = await application.answer(student_id, session_id, submission(assigned))
        assert retry.result == "correct" and retry.attempt_id != outcome.attempt_id


async def test_duplicate_submission_is_exact_replay(application, owned_session, assigned, fake_evaluator, memory_engine):
    student_id, session_id = owned_session
    request = submission(assigned)
    first = await application.answer(student_id, session_id, request)
    second = await application.answer(student_id, session_id, request)
    assert second == first
    fake_evaluator.evaluate.assert_awaited_once()
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(ExerciseAttempt)) == 1
        assert await session.scalar(select(func.count()).select_from(Message)) == 2
    with pytest.raises(AssessmentError, match="different answer"):
        await application.answer(student_id, session_id, request.model_copy(update={"answer": "4"}))


async def test_concurrent_replays_only_evaluate_and_record_once(application, owned_session, assigned, fake_evaluator):
    student_id, session_id = owned_session
    request = submission(assigned)
    first, second = await asyncio.gather(*[application.answer(student_id, session_id, request) for _ in range(2)])
    assert first == second
    fake_evaluator.evaluate.assert_awaited_once()


async def test_ownership_checked_before_evaluation(application, owned_session, assigned, fake_evaluator):
    student_id, session_id = owned_session
    with pytest.raises(SessionNotFoundError):
        await application.answer(uuid4(), session_id, submission(assigned))
    second = await application.create(student_id, "math")
    with pytest.raises(AssessmentError, match="not found"):
        await application.answer(student_id, second.id, submission(assigned))
    fake_evaluator.evaluate.assert_not_awaited()


async def test_evaluation_and_checkpoint_roll_back_on_message_failure(
    application, owned_session, assigned, fake_evaluator, memory_engine, monkeypatch,
):
    student_id, session_id = owned_session
    monkeypatch.setattr(SessionService, "append_message", AsyncMock(side_effect=RuntimeError("synthetic failure")))
    with pytest.raises(RuntimeError):
        await application.answer(student_id, session_id, submission(assigned))
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(ExerciseAttempt)) == 0
        assignment = await session.get(ExerciseAssignment, assigned.assignment_id)
        assert assignment.completed_at is None
    assert await checkpoint_values(memory_engine, student_id, session_id) is None


async def test_bad_reference_rolls_back_without_recording_student_failure(
    application, owned_session, assigned, memory_engine,
):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        exercise = await session.get(Exercise, assigned.exercise_id)
        exercise.answer_expression = "invalid reference format"
        await session.flush()
    with pytest.raises(AssessmentError, match="configuration"):
        await application.answer(student_id, session_id, submission(assigned))
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(ExerciseAttempt)) == 0


async def test_answer_keys_and_submitted_text_are_absent_from_all_checkpoint_storage(
    application, owned_session, assigned, memory_engine,
):
    student_id, session_id = owned_session
    reference, student_answer = "739251/1000", "739.251"
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        exercise = await session.get(Exercise, assigned.exercise_id)
        exercise.answer_expression = reference
        await session.flush()
    result = await application.answer(student_id, session_id, submission(assigned, student_answer))
    assert result.result == "correct"
    async with memory_engine.connect() as connection:
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
            rows = list((await connection.execute(text(f"SELECT * FROM mentoros_checkpoints.{table}"))).all())
            encoded = str(rows)
            assert reference not in encoded and student_answer not in encoded
            assert "answer_expression" not in encoded and "expected_answer" not in encoded


async def test_database_rejects_forged_assignment_link(application, owned_session, assigned, memory_engine):
    student_id, _session_id = owned_session
    second = await application.create(student_id, "math")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        session.add(ExerciseAttempt(
            student_id=student_id, session_id=second.id, exercise_id=assigned.exercise_id,
            assignment_id=assigned.assignment_id, submission_id=uuid4(), student_answer="3", result="correct",
        ))
        with pytest.raises(IntegrityError, match="fk_attempts_assignment_ownership"):
            await session.flush()


async def test_answer_endpoint_requires_server_assignment_and_returns_safe_record(
    client, owned_session, assigned, fake_evaluator,
):
    student_id, session_id = owned_session
    headers = {"X-Student-Id": str(student_id)}
    request = submission(assigned).model_dump(mode="json")
    response = await client.post(f"/api/v1/sessions/{session_id}/answer", headers=headers, json=request)
    assert response.status_code == 200, response.text
    assert response.json()["result"] == "correct"
    assert set(response.json()) == {"attempt_id", "assignment_id", "submission_id", "result", "reason"}
    assert (await client.post(f"/api/v1/sessions/{session_id}/answer", headers=headers, json=request)).json() == response.json()
    forged = await client.post(f"/api/v1/sessions/{session_id}/answer", headers=headers, json={
        **request, "expected_answer": "forged", "result": "correct",
    })
    assert forged.status_code == 422
    wrong_endpoint = await client.post(f"/api/v1/sessions/{session_id}/messages", headers=headers, json={
        "content": "3", "intent": "answer",
    })
    assert wrong_endpoint.status_code == 422


async def test_exercise_endpoint_selects_question_and_rejects_client_answer_keys(
    client, owned_session, exercise_bank,
):
    student_id, session_id = owned_session
    headers = {"X-Student-Id": str(student_id)}
    response = await client.post(f"/api/v1/sessions/{session_id}/exercises", headers=headers, json={
        "topic_code": "fractions", "difficulty": 2,
    })
    assert response.status_code == 201, response.text
    assert response.json()["topic_code"] == "fractions"
    assert "answer_expression" not in response.text and "expected_answer" not in response.text
    forged = await client.post(f"/api/v1/sessions/{session_id}/exercises", headers=headers, json={
        "topic_code": "fractions", "exercise_id": str(uuid4()), "answer_expression": "fake",
    })
    assert forged.status_code == 422


async def test_timeout_is_recorded_as_ambiguous_and_assignment_can_be_retried(
    application, owned_session, assigned, monkeypatch,
):
    monkeypatch.setattr("mentoros.domains.assessment.evaluator.evaluate_worker", slow_worker)
    application.evaluator = MathEvaluator(timeout_seconds=0.2)
    student_id, session_id = owned_session
    result = await application.answer(student_id, session_id, submission(assigned))
    assert result.result == "ambiguous" and result.reason == "timeout"
    assert (await application.resume(student_id, session_id)).active_exercise_id == assigned.exercise_id


async def test_reference_rule_validation_is_safe(application, owned_session, assigned, memory_engine):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        exercise = await session.get(Exercise, assigned.exercise_id)
        exercise.params = {"unsafe_option": "private reference configuration"}
        await session.flush()
    with pytest.raises(AssessmentError, match="configuration") as captured:
        await application.answer(student_id, session_id, submission(assigned))
    assert "private reference" not in str(captured.value)


async def test_assignment_and_answer_continue_after_process_restart(
    application, owned_session, assigned, migrated_database,
):
    student_id, session_id = owned_session
    worker = r'''
import asyncio, json, sys
from uuid import UUID
from sqlalchemy.ext.asyncio import create_async_engine
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.domains.assessment.schemas import AnswerSubmission
async def main():
    engine = create_async_engine(sys.argv[1].replace('postgresql:', 'postgresql+psycopg:', 1))
    try:
        application = TutoringSessions(engine)
        student, session, assignment = map(UUID, sys.argv[2:5])
        view = await application.resume(student, session)
        assert view.active_exercise_id is not None
        result = await application.answer(student, session, AnswerSubmission(
            assignment_id=assignment, submission_id=UUID(sys.argv[5]), answer='x = 3',
        ))
        assert result.result == 'correct'
        print(json.dumps(result.model_dump(mode='json')))
    finally:
        await engine.dispose()
if __name__ == '__main__':
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop if sys.platform == 'win32' else asyncio.new_event_loop)
'''
    request = submission(assigned, "x = 3")
    completed = await asyncio.to_thread(subprocess.run, [
        sys.executable, "-c", worker, migrated_database, str(student_id), str(session_id),
        str(assigned.assignment_id), str(request.submission_id),
    ], capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    replay = await application.answer(student_id, session_id, request)
    assert json.loads(completed.stdout) == replay.model_dump(mode="json")


async def test_api_real_dependencies_startup_assignment_answer_and_shutdown(exercise_bank, monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    app = create_app()
    headers = {"X-Student-Id": str(uuid4())}
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api,
    ):
        health = await api.get("/api/v1/health")
        assert health.status_code == 200
        created = await api.post("/api/v1/sessions", headers=headers, json={"subject_code": "math"})
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        assigned = await api.post(f"/api/v1/sessions/{session_id}/exercises", headers=headers, json={
            "topic_code": "linear_equations",
        })
        assert assigned.status_code == 201, assigned.text
        result = await api.post(f"/api/v1/sessions/{session_id}/answer", headers=headers, json={
            "assignment_id": assigned.json()["assignment_id"],
            "submission_id": str(uuid4()), "answer": "x = 3",
        })
        assert result.status_code == 200, result.text
        assert result.json()["result"] == "correct"
