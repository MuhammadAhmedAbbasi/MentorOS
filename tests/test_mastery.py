"""Mastery audit, retry, concurrency, isolation, and progress on real PostgreSQL."""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.config import get_settings
from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.models import Exercise, ExerciseAttempt
from mentoros.domains.assessment.schemas import AssignExercise, Evaluation
from mentoros.domains.memory.mastery_service import MasteryService
from mentoros.domains.memory.models import MasteryUpdate, StudentTopicMastery
from mentoros.domains.memory.service import SessionService
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
from mentoros.models import Subject, Topic
from tests.test_assessment_sessions import submission
from tests.test_sessions import checkpoint_values


async def evidence_attempt(
    engine, student_id, session_id, *, result="correct", difficulty=5, hints=0,
    attempted_at=None,
):
    """Synthetic persisted evidence for scoring service tests, including legacy attempts."""
    async with engine.begin() as connection, AsyncSession(bind=connection) as session:
        topic_id = await session.scalar(select(Topic.id).where(Topic.code == "linear_equations"))
        exercise = Exercise(
            topic_id=topic_id, question_text="Synthetic", answer_expression="3", difficulty=difficulty,
        )
        session.add(exercise)
        await session.flush()
        attempt = ExerciseAttempt(
            student_id=student_id, session_id=session_id, exercise_id=exercise.id,
            student_answer="private synthetic answer", result=result, hints_used=hints,
            **({"created_at": attempted_at} if attempted_at else {}),
        )
        session.add(attempt)
        await session.flush()
        return attempt.id


async def apply(engine, student_id, session_id, attempt_id):
    async with engine.begin() as connection, AsyncSession(bind=connection) as session:
        return await MasteryService(session).apply(student_id, session_id, attempt_id)


async def test_answer_progress_and_history_are_grounded_in_attempts(
    application, owned_session, assigned, fake_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    before = await application.progress(student_id, "math", "linear_equations")
    assert before.mastery_score is None and before.attempts_count == 0
    answer = await application.answer(student_id, session_id, submission(assigned))
    assert answer.mastery.previous_score == Decimal("0.000")
    assert answer.mastery.new_score == Decimal("0.080")
    assert answer.mastery.applied_delta == Decimal("0.080")
    assert answer.mastery.attempts_count == 1
    progress = await application.progress(student_id, "math", "linear_equations")
    assert progress.mastery_score == Decimal("0.080") and progress.attempts_count == 1
    history = await application.progress_history(student_id, "math", "linear_equations")
    assert len(history.entries) == 1 and history.next_before_sequence is None
    entry = history.entries[0]
    assert entry.attempt_id == answer.attempt_id and entry.update_id == answer.mastery.update_id
    assert entry.policy_version == "heuristic-v1"
    assert entry.evidence.result == "correct" and entry.evidence.difficulty == 4
    assert entry.evidence.raw_delta == Decimal("0.08") and entry.evidence.attempts_count_before == 0
    # Saved snapshot has only a reference; the long-term model is loaded from PostgreSQL.
    checkpoint = await checkpoint_values(memory_engine, student_id, session_id)
    assert checkpoint["mastery_update_id"] == entry.update_id and "mastery_score" not in checkpoint
    next_session = await application.create(student_id, "math")
    turn = await application.turn(student_id, next_session.id, TutoringTurn(
        content="Help with this topic", topic_code="linear_equations",
    ))
    assert turn.diagnostic_signal == "low"


async def test_ambiguous_input_has_no_mastery_evidence_or_recency_effect(
    application, owned_session, assigned, fake_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    fake_evaluator.evaluate.return_value = Evaluation(result="ambiguous", reason="unsupported_input")
    outcome = await application.answer(student_id, session_id, submission(assigned, "I do not know"))
    assert outcome.mastery.previous_score == outcome.mastery.new_score == Decimal("0.000")
    assert outcome.mastery.attempts_count == 0 and outcome.mastery.last_attempt_at is None
    progress = await application.progress(student_id, "math", "linear_equations")
    assert progress.mastery_score is None and progress.attempts_count == 0
    turn = await application.turn(student_id, session_id, TutoringTurn(content="Can you clarify?"))
    assert turn.diagnostic_signal == "unknown"
    history = await application.progress_history(student_id, "math", "linear_equations")
    assert history.entries[0].evidence.result == "ambiguous"
    assert history.entries[0].evidence.attempts_count_after == 0


async def test_ambiguous_attempt_preserves_existing_last_attempt(application, owned_session, memory_engine):
    student_id, session_id = owned_session
    old = datetime.now(UTC) - timedelta(days=8)
    first = await evidence_attempt(memory_engine, student_id, session_id, attempted_at=old)
    await apply(memory_engine, student_id, session_id, first)
    ambiguous = await evidence_attempt(memory_engine, student_id, session_id, result="ambiguous")
    unchanged = await apply(memory_engine, student_id, session_id, ambiguous)
    assert unchanged.new_score == Decimal("0.080")
    assert unchanged.last_attempt_at == old and unchanged.attempts_count == 1
    third = await evidence_attempt(memory_engine, student_id, session_id)
    spaced = await apply(memory_engine, student_id, session_id, third)
    assert spaced.new_score == Decimal("0.168") and spaced.attempts_count == 2


async def test_hints_reduce_credit_and_audit_snapshots_survive_exercise_edits(
    application, owned_session, memory_engine,
):
    student_id, session_id = owned_session
    attempt_id = await evidence_attempt(memory_engine, student_id, session_id, difficulty=10, hints=1)
    result = await apply(memory_engine, student_id, session_id, attempt_id)
    assert result.new_score == Decimal("0.050")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        attempt = await session.get(ExerciseAttempt, attempt_id)
        exercise = await session.get(Exercise, attempt.exercise_id)
        exercise.difficulty = 1
        await session.flush()
    replay = await apply(memory_engine, student_id, session_id, attempt_id)
    assert replay == result
    history = await application.progress_history(student_id, "math", "linear_equations")
    assert history.entries[0].evidence.difficulty == 10
    assert history.entries[0].evidence.hints_used == 1
    assert history.entries[0].evidence.hint_weight == Decimal("0.5")


async def test_concurrent_topic_updates_from_different_sessions_do_not_lose_evidence(
    application, owned_session, memory_engine,
):
    student_id, session_id = owned_session
    second_session = await application.create(student_id, "math")
    first = await evidence_attempt(memory_engine, student_id, session_id)
    second = await evidence_attempt(memory_engine, student_id, second_session.id)
    await asyncio.gather(
        apply(memory_engine, student_id, session_id, first),
        apply(memory_engine, student_id, second_session.id, second),
    )
    progress = await application.progress(student_id, "math", "linear_equations")
    assert progress.mastery_score == Decimal("0.160") and progress.attempts_count == 2
    history = await application.progress_history(student_id, "math", "linear_equations")
    newest, oldest = history.entries
    assert newest.previous_score == oldest.new_score == Decimal("0.080")
    assert newest.new_score == Decimal("0.160")


async def test_concurrent_scoring_of_same_attempt_applies_once(application, owned_session, memory_engine):
    student_id, session_id = owned_session
    attempt_id = await evidence_attempt(memory_engine, student_id, session_id)
    first, second = await asyncio.gather(*[
        apply(memory_engine, student_id, session_id, attempt_id) for _ in range(2)
    ])
    assert first == second
    assert (await application.progress(student_id, "math", "linear_equations")).attempts_count == 1
    assert len((await application.progress_history(student_id, "math", "linear_equations")).entries) == 1


async def test_answer_replay_returns_original_mastery_change_after_later_progress(
    application, owned_session, assigned, fake_evaluator,
):
    student_id, session_id = owned_session
    request = submission(assigned)
    first = await application.answer(student_id, session_id, request)
    next_assignment = await application.assign(student_id, session_id, AssignExercise(topic_code="linear_equations"))
    second = await application.answer(student_id, session_id, submission(next_assignment))
    replay = await application.answer(student_id, session_id, request)
    assert replay == first and replay.mastery.new_score == Decimal("0.080")
    assert second.mastery.new_score == Decimal("0.160")
    assert fake_evaluator.evaluate.await_count == 2


async def test_forged_evidence_identity_cannot_update_mastery(application, owned_session, memory_engine):
    student_id, session_id = owned_session
    attempt_id = await evidence_attempt(memory_engine, student_id, session_id)
    other_session = await application.create(student_id, "math")
    for identity, target in ((uuid4(), session_id), (student_id, other_session.id)):
        with pytest.raises(AssessmentError, match="attempt not found"):
            await apply(memory_engine, identity, target, attempt_id)
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(MasteryUpdate)) == 0
        assert await session.scalar(select(func.count()).select_from(StudentTopicMastery)) == 0


async def test_database_rejects_cross_student_audit_ownership(application, owned_session, memory_engine):
    student_id, session_id = owned_session
    attempt_id = await evidence_attempt(memory_engine, student_id, session_id)
    other_id = uuid4()
    await application.create(other_id, "math")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        topic_id = await session.scalar(select(Topic.id).where(Topic.code == "linear_equations"))
        session.add(MasteryUpdate(
            student_id=other_id, topic_id=topic_id, attempt_id=attempt_id,
            previous_score=Decimal(0), new_score=Decimal("0.08"),
        ))
        with pytest.raises(IntegrityError, match="fk_mastery_updates_student_attempt"):
            await session.flush()


async def test_all_scoring_writes_rollback_when_conversation_persistence_fails(
    application, owned_session, assigned, fake_evaluator, memory_engine, monkeypatch,
):
    student_id, session_id = owned_session
    monkeypatch.setattr(SessionService, "append_message", AsyncMock(side_effect=RuntimeError("synthetic failure")))
    with pytest.raises(RuntimeError):
        await application.answer(student_id, session_id, submission(assigned))
    async with AsyncSession(memory_engine) as session:
        for model in (ExerciseAttempt, MasteryUpdate, StudentTopicMastery):
            assert await session.scalar(select(func.count()).select_from(model)) == 0
    assert await checkpoint_values(memory_engine, student_id, session_id) is None


async def test_history_is_bounded_ordered_and_scoped_to_student_and_subject(
    application, owned_session, memory_engine,
):
    student_id, session_id = owned_session
    for _ in range(3):
        attempt_id = await evidence_attempt(memory_engine, student_id, session_id)
        await apply(memory_engine, student_id, session_id, attempt_id)
    page1 = await application.progress_history(student_id, "math", "linear_equations", limit=2)
    page2 = await application.progress_history(
        student_id, "math", "linear_equations", limit=2, before_sequence=page1.next_before_sequence,
    )
    assert len(page1.entries) == 2 and len(page2.entries) == 1
    assert page1.entries[-1].sequence > page2.entries[0].sequence
    assert page2.next_before_sequence is None
    assert "private synthetic answer" not in str(page1)
    assert (await application.progress_history(uuid4(), "math", "linear_equations")).entries == ()
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        subject = Subject(code="science", name="Science")
        session.add(subject)
        await session.flush()
        session.add(Topic(subject_id=subject.id, code="linear_equations", name="Science topic", difficulty=4))
        await session.flush()
    assert (await application.progress(student_id, "science", "linear_equations")).mastery_score is None
    assert (await application.progress_history(student_id, "science", "linear_equations")).entries == ()


async def test_progress_api_is_read_only_scoped_and_development_only(
    client, application, owned_session, assigned, fake_evaluator, monkeypatch,
):
    student_id, session_id = owned_session
    await application.answer(student_id, session_id, submission(assigned))
    headers = {"X-Student-Id": str(student_id)}
    response = await client.get("/api/v1/progress/math/linear_equations", headers=headers)
    assert response.status_code == 200 and response.json()["mastery_score"] == "0.080"
    history = await client.get("/api/v1/progress/math/linear_equations/history?limit=1", headers=headers)
    assert history.status_code == 200 and len(history.json()["entries"]) == 1
    other = await client.get("/api/v1/progress/math/linear_equations", headers={"X-Student-Id": str(uuid4())})
    assert other.json()["mastery_score"] is None and other.json()["attempts_count"] == 0
    invalid = await client.get("/api/v1/progress/math/linear_equations/history?limit=51", headers=headers)
    assert invalid.status_code == 422
    monkeypatch.setattr(get_settings(), "app_env", "production")
    denied = await client.get("/api/v1/progress/math/linear_equations", headers=headers)
    assert denied.status_code == 403


async def test_student_deletion_cascades_mastery_and_audit_data(
    application, owned_session, assigned, fake_evaluator, memory_engine,
):
    student_id, session_id = owned_session
    await application.answer(student_id, session_id, submission(assigned))
    async with memory_engine.begin() as connection:
        await connection.execute(text("DELETE FROM students WHERE id=:id"), {"id": student_id})
        for table in ("mastery_updates", "student_topic_mastery", "exercise_attempts"):
            assert await connection.scalar(text(f"SELECT count(*) FROM {table}")) == 0


async def test_out_of_order_attempt_timestamps_do_not_rewind_recency(
    application, owned_session, memory_engine,
):
    student_id, session_id = owned_session
    now = datetime.now(UTC)
    recent = await evidence_attempt(memory_engine, student_id, session_id, attempted_at=now)
    await apply(memory_engine, student_id, session_id, recent)
    older = await evidence_attempt(memory_engine, student_id, session_id, attempted_at=now-timedelta(days=8))
    result = await apply(memory_engine, student_id, session_id, older)
    assert result.last_attempt_at == now and result.new_score == Decimal("0.160")
    history = await application.progress_history(student_id, "math", "linear_equations")
    assert history.entries[0].evidence.recency_weight == Decimal(1)


async def test_unevaluated_conversation_cannot_change_mastery(
    application, owned_session, assigned, fake_evaluator,
):
    student_id, session_id = owned_session
    await application.answer(student_id, session_id, submission(assigned))
    before = await application.progress(student_id, "math", "linear_equations")
    turn = await application.turn(student_id, session_id, TutoringTurn(content="I understand everything now!"))
    after = await application.progress(student_id, "math", "linear_equations")
    assert after == before
    assert turn.decision.status == "decision_only"


async def test_no_automatic_scoring_for_pre_day7_replays(application, owned_session, memory_engine):
    from mentoros.domains.assessment.models import ExerciseAssignment
    from mentoros.domains.assessment.schemas import AnswerSubmission

    student_id, session_id = owned_session
    request_id = uuid4()
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        topic_id = await session.scalar(select(Topic.id).where(Topic.code == "linear_equations"))
        exercise = Exercise(topic_id=topic_id, question_text="Legacy", answer_expression="3", difficulty=4)
        session.add(exercise)
        await session.flush()
        assignment = ExerciseAssignment(
            student_id=student_id, session_id=session_id, exercise_id=exercise.id, completed_at=datetime.now(UTC),
        )
        session.add(assignment)
        await session.flush()
        attempt = ExerciseAttempt(
            student_id=student_id, session_id=session_id, exercise_id=exercise.id,
            assignment_id=assignment.id, submission_id=request_id,
            student_answer="3", result="correct", evaluation_reason="equivalent",
        )
        session.add(attempt)
        await session.flush()
        assignment_id = assignment.id
    replay = await application.answer(student_id, session_id, AnswerSubmission(
        assignment_id=assignment_id, submission_id=request_id, answer="3",
    ))
    assert replay.result == "correct" and replay.mastery is None
    assert (await application.progress(student_id, "math", "linear_equations")).mastery_score is None
    assert (await application.progress_history(student_id, "math", "linear_equations")).entries == ()
