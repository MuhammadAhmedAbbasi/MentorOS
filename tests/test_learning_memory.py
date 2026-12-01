"""Hypothesis provenance, confidence gates, continuity, isolation and atomic events on PostgreSQL."""

import asyncio
import json
import subprocess
import sys
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.config import get_settings
from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.models import Exercise, ExerciseAttempt
from mentoros.domains.assessment.schemas import AssignExercise, Evaluation, Evaluator
from mentoros.domains.assessment.seed import seed_error_pattern_exercises
from mentoros.domains.memory.learning_service import LearningMemoryService
from mentoros.domains.memory.models import (
    LearningEvent,
    MasteryUpdate,
    MisconceptionObservation,
    StudentMisconception,
    StudentTopicMastery,
)
from mentoros.domains.memory.service import SessionService
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
from mentoros.main import create_app
from mentoros.models import Misconception, Subject, Topic
from tests.test_assessment_sessions import submission
from tests.test_sessions import checkpoint_values


@pytest.fixture
async def patterns_bank(memory_engine):
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        await seed_error_pattern_exercises(session)
        await seed_error_pattern_exercises(session)
        assert await session.scalar(select(func.count()).select_from(Exercise)) == 4
        assert await session.scalar(select(func.count()).select_from(Misconception)) == 2


@pytest.fixture
def pattern_evaluator(application):
    evaluator = AsyncMock(spec=Evaluator)

    async def evaluate(answer, expected, rules):
        return Evaluation(result="incorrect", reason="not_equivalent", misconception_codes=(rules.error_patterns[0].code,))

    evaluator.evaluate.side_effect = evaluate
    application.evaluator = evaluator
    return evaluator


async def wrong_answer(application, student_id, session_id, difficulty=3, answer=None):
    assignment = await application.assign(student_id, session_id, AssignExercise(topic_code="fractions", difficulty=difficulty))
    request = submission(assignment, answer if answer is not None else "2/5" if assignment.difficulty == 3 else "3/7")
    result = await application.answer(student_id, session_id, request)
    return assignment, request, result


async def test_single_real_error_stays_internal_and_second_distinct_question_confirms(
    application, owned_session, patterns_bank, memory_engine,
):
    student_id, session_id = owned_session
    first, _, first_result = await wrong_answer(application, student_id, session_id)
    assert first_result.result == "incorrect" and "misconception" not in str(first_result.model_dump())
    assert (await application.misconceptions(student_id, "math", "fractions")).confirmed == ()
    turn = await application.turn(student_id, session_id, TutoringTurn(content="Please explain"))
    assert turn.decision.action == "explain"
    async with AsyncSession(memory_engine) as session:
        hypothesis = await session.scalar(select(StudentMisconception))
        assert hypothesis.confidence == Decimal("0.400") and hypothesis.evidence_count == 1
        assert await session.scalar(select(func.count()).select_from(MisconceptionObservation)) == 1
    second, _, _ = await wrong_answer(application, student_id, session_id, difficulty=4)
    assert second.exercise_id != first.exercise_id
    confirmed = (await application.misconceptions(student_id, "math", "fractions")).confirmed
    assert len(confirmed) == 1 and confirmed[0].confidence == Decimal("0.600")
    assert confirmed[0].independent_exercises == 2
    followup = await application.create(student_id, "math")
    teaching = await application.turn(student_id, followup.id, TutoringTurn(content="Help", topic_code="fractions"))
    assert teaching.decision.action == "worked_example"
    assert teaching.decision.reason == "repeated_error_pattern_evidence"
    saved = await checkpoint_values(memory_engine, student_id, followup.id)
    assert saved["context"] is None and saved["student_message"] is None


async def test_same_exercise_and_network_replays_cannot_inflate_confidence(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        await session.execute(delete(Exercise).where(Exercise.difficulty == 4))  # one remaining fractions question
    first, request, result = await wrong_answer(application, student_id, session_id)
    assert await application.answer(student_id, session_id, request) == result
    second, _, _ = await wrong_answer(application, student_id, session_id)
    assert first.exercise_id == second.exercise_id
    async with AsyncSession(memory_engine) as session:
        summary = await session.scalar(select(StudentMisconception))
        assert summary.evidence_count == 1 and summary.confidence == Decimal("0.400")
        assert await session.scalar(select(func.count()).select_from(MisconceptionObservation)) == 1
        assert await session.scalar(select(func.count()).select_from(LearningEvent)) == 5  # two events per attempt + one observation
    assert (await application.misconceptions(student_id, "math", "fractions")).confirmed == ()
    assert pattern_evaluator.evaluate.await_count == 2


@pytest.mark.parametrize("result,reason", [("correct", "equivalent"), ("ambiguous", "unsupported_input"), ("incorrect", "not_equivalent")])
async def test_no_matching_pattern_means_no_misconception_evidence(
    application, owned_session, patterns_bank, fake_evaluator, memory_engine, result, reason,
):
    fake_evaluator.evaluate.return_value = Evaluation(result=result, reason=reason)
    student_id, session_id = owned_session
    await wrong_answer(application, student_id, session_id, answer="unmatched text")
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(StudentMisconception)) == 0
        assert await session.scalar(select(func.count()).select_from(MisconceptionObservation)) == 0
        assert await session.scalar(select(func.count()).select_from(LearningEvent)) == 2


async def test_invented_or_wrong_topic_catalog_code_is_rejected_before_writes(
    application, owned_session, patterns_bank, fake_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    fake_evaluator.evaluate.return_value = Evaluation(result="incorrect", reason="not_equivalent", misconception_codes=("partial_distribution",))
    with pytest.raises(AssessmentError, match="unsupported error pattern"):
        await wrong_answer(application, student_id, session_id)
    async with AsyncSession(memory_engine) as session:
        for model in (ExerciseAttempt, MasteryUpdate, MisconceptionObservation, LearningEvent):
            assert await session.scalar(select(func.count()).select_from(model)) == 0


async def test_structured_events_are_idempotent_private_and_bounded(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    _, request, result = await wrong_answer(application, student_id, session_id, answer="private student marker")
    await application.answer(student_id, session_id, request)
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        await LearningMemoryService(session).record(student_id, session_id, result.attempt_id, result.mastery)
        rows = list(await session.scalars(select(LearningEvent)))
        assert len(rows) == 3
        assert "private student marker" not in str([row.payload for row in rows])
        assert "answer_expression" not in str([row.payload for row in rows])
    page1 = await application.learning_events(student_id, limit=1)
    page2 = await application.learning_events(student_id, limit=1, before_id=page1.next_before_id)
    assert len(page1.events) == len(page2.events) == 1
    assert page2.next_before_id is None
    assert {page1.events[0].event_type, page2.events[0].event_type} == {"attempt_evaluated", "mastery_updated"}
    assert "misconception_id" not in str(page1) + str(page2)
    assert (await application.learning_events(uuid4())).events == ()


async def test_memory_concurrent_answers_across_sessions_preserve_independent_support(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, first_session = owned_session
    second_session = (await application.create(student_id, "math")).id
    first = await application.assign(student_id, first_session, AssignExercise(topic_code="fractions", difficulty=3))
    second = await application.assign(student_id, second_session, AssignExercise(topic_code="fractions", difficulty=4))
    await asyncio.gather(
        application.answer(student_id, first_session, submission(first, "first error")),
        application.answer(student_id, second_session, submission(second, "second error")),
    )
    confirmed = (await application.misconceptions(student_id, "math", "fractions")).confirmed
    assert confirmed[0].independent_exercises == 2 and confirmed[0].confidence == Decimal("0.600")
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(LearningEvent)) == 6


async def test_single_submission_concurrent_retries_record_one_observation(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    assigned = await application.assign(student_id, session_id, AssignExercise(topic_code="fractions", difficulty=3))
    request = submission(assigned, "2/5")
    first, second = await asyncio.gather(*[application.answer(student_id, session_id, request) for _ in range(2)])
    assert first == second
    pattern_evaluator.evaluate.assert_awaited_once()
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(MisconceptionObservation)) == 1
        assert await session.scalar(select(func.count()).select_from(LearningEvent)) == 3


async def test_event_and_observation_failures_roll_back_entire_answer(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine, monkeypatch,
):
    student_id, session_id = owned_session
    assigned = await application.assign(student_id, session_id, AssignExercise(topic_code="fractions", difficulty=3))
    monkeypatch.setattr(SessionService, "append_message", AsyncMock(side_effect=RuntimeError("synthetic failure")))
    with pytest.raises(RuntimeError):
        await application.answer(student_id, session_id, submission(assigned, "2/5"))
    async with AsyncSession(memory_engine) as session:
        for model in (ExerciseAttempt, MasteryUpdate, StudentTopicMastery, StudentMisconception, MisconceptionObservation, LearningEvent):
            assert await session.scalar(select(func.count()).select_from(model)) == 0
    assert await checkpoint_values(memory_engine, student_id, session_id) is None


async def test_legacy_high_confidence_without_provenance_is_not_confirmed(
    application, owned_session, patterns_bank, memory_engine,
):
    student_id, _session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        catalog = await session.scalar(select(Misconception).where(Misconception.code == "add_numerators_and_denominators"))
        session.add(StudentMisconception(
            student_id=student_id, topic_id=catalog.topic_id, misconception_id=catalog.id,
            confidence=Decimal("0.900"), evidence_count=20,
        ))
        await session.flush()
    assert (await application.misconceptions(student_id, "math", "fractions")).confirmed == ()


async def test_public_memory_isolated_by_student_subject_and_development_identity(
    client, application, owned_session, patterns_bank, pattern_evaluator, memory_engine, monkeypatch,
):
    student_id, session_id = owned_session
    await wrong_answer(application, student_id, session_id)
    await wrong_answer(application, student_id, session_id, difficulty=4)
    headers = {"X-Student-Id": str(student_id)}
    visible = await client.get("/api/v1/progress/math/fractions/misconceptions", headers=headers)
    assert visible.status_code == 200 and len(visible.json()["confirmed"]) == 1
    events = await client.get("/api/v1/progress/learning-events?limit=2", headers=headers)
    assert events.status_code == 200 and len(events.json()["events"]) == 2
    other = await client.get("/api/v1/progress/math/fractions/misconceptions", headers={"X-Student-Id": str(uuid4())})
    assert other.json()["confirmed"] == []
    invalid = await client.get("/api/v1/progress/learning-events?limit=51", headers=headers)
    assert invalid.status_code == 422
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        subject = Subject(code="science", name="Science")
        session.add(subject)
        await session.flush()
        session.add(Topic(subject_id=subject.id, code="fractions", name="Science fractions", difficulty=1))
        await session.flush()
    assert (await application.misconceptions(student_id, "science", "fractions")).confirmed == ()
    monkeypatch.setattr(get_settings(), "app_env", "production")
    assert (await client.get("/api/v1/progress/math/fractions/misconceptions", headers=headers)).status_code == 403
    assert (await client.get("/api/v1/progress/learning-events", headers=headers)).status_code == 403


async def test_database_rejects_cross_student_observations_and_events(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    assigned, _, result = await wrong_answer(application, student_id, session_id)
    other = uuid4()
    await application.create(other, "math")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        catalog = await session.scalar(select(Misconception).where(Misconception.code == "partial_distribution"))
        session.add(MisconceptionObservation(
            student_id=other, topic_id=catalog.topic_id, misconception_id=catalog.id,
            attempt_id=result.attempt_id, exercise_id=assigned.exercise_id,
            detector_version="authored-match-v1", observed_at=result.mastery.last_attempt_at,
        ))
        with pytest.raises(IntegrityError, match="fk_observations_attempt_owner"):
            await session.flush()
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        session.add(LearningEvent(student_id=other, session_id=session_id, event_type="forged", payload={}))
        with pytest.raises(IntegrityError, match="fk_learning_events_student_session"):
            await session.flush()


async def test_student_and_session_deletion_remove_support_and_sensitive_memory(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, first_session = owned_session
    second_session = (await application.create(student_id, "math")).id
    await wrong_answer(application, student_id, first_session)
    await wrong_answer(application, student_id, second_session, difficulty=4)
    async with memory_engine.begin() as connection:
        await connection.execute(text("DELETE FROM tutoring_sessions WHERE id=:id"), {"id": first_session})
    assert (await application.misconceptions(student_id, "math", "fractions")).confirmed == ()
    async with memory_engine.begin() as connection:
        assert await connection.scalar(select(func.count()).select_from(LearningEvent)) == 3
        await connection.execute(text("DELETE FROM students WHERE id=:id"), {"id": student_id})
        for model in (MisconceptionObservation, StudentMisconception, LearningEvent, ExerciseAttempt):
            assert await connection.scalar(select(func.count()).select_from(model)) == 0


async def test_confirmed_memory_survives_new_python_process(
    application, owned_session, patterns_bank, pattern_evaluator, migrated_database,
):
    student_id, session_id = owned_session
    await wrong_answer(application, student_id, session_id)
    await wrong_answer(application, student_id, session_id, difficulty=4)
    worker = r'''
import asyncio, json, sys
from uuid import UUID
from sqlalchemy.ext.asyncio import create_async_engine
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
async def main():
    engine = create_async_engine(sys.argv[1].replace('postgresql:', 'postgresql+psycopg:', 1))
    try:
        app = TutoringSessions(engine)
        student = UUID(sys.argv[2])
        memory = await app.misconceptions(student, 'math', 'fractions')
        assert len(memory.confirmed) == 1 and memory.confirmed[0].independent_exercises == 2
        session = await app.create(student, 'math')
        turn = await app.turn(student, session.id, TutoringTurn(content='Help', topic_code='fractions'))
        assert turn.decision.action == 'worked_example'
        print(json.dumps({'memory': 'passed'}))
    finally:
        await engine.dispose()
if __name__ == '__main__':
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop if sys.platform == 'win32' else asyncio.new_event_loop)
'''
    result = await asyncio.to_thread(subprocess.run, [sys.executable, "-c", worker, migrated_database, str(student_id)],
                                     capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["memory"] == "passed"


async def test_real_api_confirms_two_pattern_errors_without_checkpointing_sensitive_material(patterns_bank):
    app = create_app()
    headers = {"X-Student-Id": str(uuid4())}
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api,
    ):
        created = await api.post("/api/v1/sessions", headers=headers, json={"subject_code": "math"})
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        for difficulty, wrong in ((3, "2/5"), (4, "3/7")):
            assigned = await api.post(f"/api/v1/sessions/{session_id}/exercises", headers=headers, json={
                "topic_code": "fractions", "difficulty": difficulty,
            })
            assert assigned.status_code == 201, assigned.text
            result = await api.post(f"/api/v1/sessions/{session_id}/answer", headers=headers, json={
                "assignment_id": assigned.json()["assignment_id"], "submission_id": str(uuid4()), "answer": wrong,
            })
            assert result.status_code == 200 and result.json()["result"] == "incorrect", result.text
            assert "misconception" not in result.text
            memory = await api.get("/api/v1/progress/math/fractions/misconceptions", headers=headers)
            assert len(memory.json()["confirmed"]) == (0 if difficulty == 3 else 1)
        teaching = await api.post(f"/api/v1/sessions/{session_id}/messages", headers=headers, json={"content": "Help"})
        assert teaching.json()["decision"]["action"] == "worked_example"
        events = await api.get("/api/v1/progress/learning-events", headers=headers)
        assert len(events.json()["events"]) == 4


async def test_foreign_attempt_cannot_be_used_to_record_learning_memory(
    application, owned_session, patterns_bank, pattern_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    _, _, result = await wrong_answer(application, student_id, session_id)
    other_session = await application.create(student_id, "math")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        with pytest.raises(AssessmentError, match="attempt not found"):
            await LearningMemoryService(session).record(student_id, other_session.id, result.attempt_id, result.mastery)


async def test_catalog_topic_mismatch_rejected_by_database(application, owned_session, patterns_bank, memory_engine):
    student_id, _session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        catalog = await session.scalar(select(Misconception).where(Misconception.code == "partial_distribution"))
        fractions = await session.scalar(select(Topic.id).where(Topic.code == "fractions"))
        session.add(StudentMisconception(
            student_id=student_id, topic_id=fractions, misconception_id=catalog.id,
            confidence=Decimal("0.4"), evidence_count=1,
        ))
        with pytest.raises(IntegrityError, match="fk_student_misconceptions_topic_catalog"):
            await session.flush()
