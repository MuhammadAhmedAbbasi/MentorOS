"""Session/message/checkpoint integration against disposable, fully migrated PostgreSQL."""

import asyncio
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from mentoros.api.routes.sessions import session_application
from mentoros.core.config import get_settings
from mentoros.core.exceptions import (
    AssessmentError,
    SessionClosedError,
    SessionNotFoundError,
    TopicNotFoundError,
)
from mentoros.domains.curriculum.data.mathematics import MATHEMATICS
from mentoros.domains.curriculum.seed import seed_subject
from mentoros.domains.memory.models import Message
from mentoros.domains.memory.service import SessionService, thread_id
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
from mentoros.domains.tutoring.services.context import ContextRequest
from mentoros.domains.tutoring.services.postgres_context import PostgresContextLoader
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.infrastructure.database.checkpoints import transactional_saver
from mentoros.main import create_app
from mentoros.models import (
    Misconception,
    Student,
    StudentMisconception,
    StudentTopicMastery,
    Subject,
    Topic,
)


@pytest.fixture
async def memory_engine(migrated_database):
    engine = create_async_engine(migrated_database.replace("postgresql:", "postgresql+psycopg:", 1))
    async with engine.begin() as connection, AsyncSession(bind=connection) as session:
        await seed_subject(session, MATHEMATICS)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
def application(memory_engine):
    return TutoringSessions(memory_engine)


@pytest.fixture
async def owned_session(application):
    student_id = uuid4()
    record = await application.create(student_id, "math")
    return student_id, record.id


@pytest.fixture
async def client(application, monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", os.environ.get("APP_ENV", "development"))
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[session_application] = lambda: application
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        get_settings.cache_clear()


async def checkpoint_values(engine, student_id, session_id):
    async with engine.begin() as connection:
        saver = await transactional_saver(connection)
        saved = await saver.aget_tuple({"configurable": {"thread_id": thread_id(student_id, session_id)}})
        return saved.checkpoint["channel_values"] if saved else None


async def checkpoint_count(engine):
    async with engine.connect() as connection:
        return await connection.scalar(text("SELECT count(*) FROM mentoros_checkpoints.checkpoints"))


async def checkpoint_storage(engine):
    async with engine.connect() as connection:
        checkpoint = await connection.scalar(text(
            "SELECT checkpoint FROM mentoros_checkpoints.checkpoints ORDER BY checkpoint_id DESC LIMIT 1"
        ))
        blobs = list((await connection.execute(text(
            "SELECT channel, blob FROM mentoros_checkpoints.checkpoint_blobs"
        ))).all())
        writes = list((await connection.execute(text(
            "SELECT channel, blob FROM mentoros_checkpoints.checkpoint_writes"
        ))).all())
        return checkpoint, blobs, writes


async def test_create_and_resume_real_student(application, memory_engine):
    student_id = uuid4()
    first = await application.create(student_id, "math")
    second = await application.create(student_id, "math")
    view = await application.resume(student_id, first.id)
    assert view.session == first and first.id != second.id
    assert view.recent_messages == () and view.current_topic_code is None
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(Student)) == 1


async def test_unknown_subject_does_not_provision_student(application, memory_engine):
    with pytest.raises(TopicNotFoundError):
        await application.create(uuid4(), "missing")
    async with AsyncSession(memory_engine) as session:
        assert await session.scalar(select(func.count()).select_from(Student)) == 0


async def test_bounded_ordered_conversation_records(memory_engine, application, owned_session):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        service = SessionService(session)
        for number in range(9):
            await service.append_message(
                student_id, session_id, role="assistant" if number % 2 else "student",
                content=f"message {number}",
            )
        with pytest.raises(ValueError, match="between 1 and 6"):
            await service.recent_messages(student_id, session_id, limit=7)
    view = await application.resume(student_id, session_id)
    assert [message.content for message in view.recent_messages] == [f"message {i}" for i in range(3, 9)]
    assert [message.role for message in view.recent_messages] == ["assistant", "student"] * 3
    assert [message.sequence for message in view.recent_messages] == sorted(
        message.sequence for message in view.recent_messages
    )


async def test_context_reads_real_scoped_evidence(memory_engine, application, owned_session, monkeypatch):
    student_id, session_id = owned_session
    other = uuid4()
    await application.create(other, "math")
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        topic_ids = dict((await session.execute(select(Topic.code, Topic.id))).all())
        for identity, score in ((student_id, "0.5"), (other, "0.99")):
            session.add(StudentTopicMastery(
                student_id=identity, topic_id=topic_ids["linear_equations"],
                mastery_score=Decimal(score), attempts_count=3,
            ))
        prerequisites = await PostgresContextLoader(session).curriculum.prerequisites(
            await session.scalar(select(Subject.id).where(Subject.code == "math")),
            topic_ids["linear_equations"],
        )
        assert prerequisites
        session.add(StudentTopicMastery(
            student_id=student_id, topic_id=prerequisites[0].id,
            mastery_score=Decimal("0.2"), attempts_count=2,
        ))
        misconception = Misconception(
            topic_id=topic_ids["linear_equations"], code="synthetic_hypothesis", description="Synthetic",
        )
        session.add(misconception)
        await session.flush()
        session.add(StudentMisconception(
            student_id=student_id, topic_id=topic_ids["linear_equations"],
            misconception_id=misconception.id, confidence=Decimal("0.4"), evidence_count=1,
        ))
        await SessionService(session).append_message(
            student_id, session_id, role="student", content="x" * 2000,
        )
    loaded_contexts = []
    original_load = PostgresContextLoader.load

    async def capture_context(loader, request):
        context = await original_load(loader, request)
        loaded_contexts.append(context)
        return context

    monkeypatch.setattr(PostgresContextLoader, "load", capture_context)
    result = await application.turn(student_id, session_id, TutoringTurn(
        content="Please help", topic_code="linear_equations",
    ))
    assert result.diagnostic_signal == "medium"
    assert result.decision.action == "review_prerequisite"
    assert loaded_contexts[0].mastery.score == 0.5
    assert loaded_contexts[0].recent_messages[0].content == "x" * 1000
    assert loaded_contexts[0].misconceptions[0].evidence_count == 1
    saved = await checkpoint_values(memory_engine, student_id, session_id)
    assert saved["context"] is None
    assert saved["student_message"] is None
    checkpoint, blobs, writes = await checkpoint_storage(memory_engine)
    assert checkpoint["channel_values"]["student_message"] is None
    assert checkpoint["channel_values"]["context"] is None
    assert not {"student_message", "context"}.intersection(row.channel for row in blobs)
    assert not {"student_message", "context"}.intersection(row.channel for row in writes)
    assert "Please help" not in str(checkpoint)
    assert "x" * 100 not in str(blobs)


async def test_turn_continuity_and_fresh_intent_defaults(application, memory_engine, owned_session):
    student_id, session_id = owned_session
    first = await application.turn(student_id, session_id, TutoringTurn(
        content="What is a fraction?", topic_code="fractions", requested_action="explain",
    ))
    assert first.decision.action == "explain" and first.decision.status == "decision_only"
    second = await application.turn(student_id, session_id, TutoringTurn(content="42"))
    assert second.current_topic_code == "fractions"
    assert second.route == "conversation" and second.decision.action == "diagnose"
    saved = await checkpoint_values(memory_engine, student_id, session_id)
    assert saved["requested_action"] is None
    assert saved["context"] is None
    assert saved["student_message"] is None
    assert saved["current_topic_code"] == "fractions"
    assert saved["decision"].action == "diagnose"
    assert "What is a fraction?" not in str(saved)
    assert "Please help" not in str(saved)
    view = await application.resume(student_id, session_id)
    assert [message.role for message in view.recent_messages] == ["student", "student"]
    assert view.current_topic_code == "fractions"
    assert "expected_answer" not in saved and "answer_expression" not in saved
    cleared = await application.turn(student_id, session_id, TutoringTurn(content="New question", topic_code=None))
    assert cleared.current_topic_code is None


@pytest.mark.parametrize("operation", ["resume", "turn", "messages", "context", "append"])
async def test_foreign_and_missing_sessions_are_indistinguishable(
    operation, application, memory_engine, owned_session,
):
    student_id, session_id = owned_session
    await application.turn(student_id, session_id, TutoringTurn(content="Private learning message"))
    before = await checkpoint_count(memory_engine)
    for identity, target in ((uuid4(), session_id), (student_id, uuid4())):
        with pytest.raises(SessionNotFoundError, match="Session not found"):
            if operation == "resume":
                await application.resume(identity, target)
            elif operation == "turn":
                await application.turn(identity, target, TutoringTurn(content="Intrusion"))
            else:
                async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
                    if operation == "messages":
                        await SessionService(session).recent_messages(identity, target)
                    elif operation == "append":
                        await SessionService(session).append_message(identity, target, role="student", content="Intrusion")
                    else:
                        await PostgresContextLoader(session).load(ContextRequest(
                            student_id=identity, session_id=target, subject_code="math",
                        ))
    assert await checkpoint_count(memory_engine) == before


async def test_subject_and_exercise_context_checks(memory_engine, owned_session):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        session.add(Subject(code="science", name="Science"))
        await session.flush()
        loader = PostgresContextLoader(session)
        with pytest.raises(SessionNotFoundError):
            await loader.load(ContextRequest(student_id=student_id, session_id=session_id, subject_code="science"))
        with pytest.raises(AssessmentError, match="assignment"):
            await loader.load(ContextRequest(
                student_id=student_id, session_id=session_id, subject_code="math", active_exercise_id=uuid4(),
            ))


async def test_unknown_topic_rolls_back_entire_turn(application, memory_engine, owned_session):
    student_id, session_id = owned_session
    with pytest.raises(TopicNotFoundError):
        await application.turn(student_id, session_id, TutoringTurn(content="Test", topic_code="missing"))
    assert await checkpoint_values(memory_engine, student_id, session_id) is None
    assert (await application.resume(student_id, session_id)).recent_messages == ()


async def test_message_failure_rolls_back_new_checkpoints(application, memory_engine, owned_session, monkeypatch):
    student_id, session_id = owned_session
    monkeypatch.setattr(SessionService, "append_message", AsyncMock(side_effect=RuntimeError("synthetic failure")))
    with pytest.raises(RuntimeError, match="synthetic failure"):
        await application.turn(student_id, session_id, TutoringTurn(content="Test", topic_code="fractions"))
    assert await checkpoint_values(memory_engine, student_id, session_id) is None
    assert await checkpoint_count(memory_engine) == 0


async def test_concurrent_turns_serialize_on_session_lock(application, memory_engine, owned_session):
    student_id, session_id = owned_session
    await asyncio.gather(*(
        application.turn(student_id, session_id, TutoringTurn(content=f"Concurrent {i}", topic_code="fractions"))
        for i in range(2)
    ))
    saved = await checkpoint_values(memory_engine, student_id, session_id)
    assert saved["context"] is None
    assert saved["student_message"] is None
    assert len((await application.resume(student_id, session_id)).recent_messages) == 2


async def test_closed_session_rejects_new_messages(application, memory_engine, owned_session):
    student_id, session_id = owned_session
    async with memory_engine.begin() as connection, AsyncSession(bind=connection) as session:
        owner = await SessionService(session).owned(student_id, session_id)
        owner.ended_at = datetime.now(UTC)
        await session.flush()
    with pytest.raises(SessionClosedError):
        await application.turn(student_id, session_id, TutoringTurn(content="Test"))
    assert await checkpoint_values(memory_engine, student_id, session_id) is None


async def test_student_deletion_removes_messages_and_all_checkpoint_material(application, memory_engine, owned_session):
    student_id, session_id = owned_session
    await application.turn(student_id, session_id, TutoringTurn(content="Synthetic private text", topic_code="fractions"))
    assert await checkpoint_count(memory_engine) > 0
    async with memory_engine.begin() as connection:
        await connection.execute(text("DELETE FROM students WHERE id=:id"), {"id": student_id})
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
            assert await connection.scalar(text(f"SELECT count(*) FROM mentoros_checkpoints.{table}")) == 0
        assert await connection.scalar(select(func.count()).select_from(Message)) == 0


async def test_api_multiple_requests_and_new_application(client, application):
    headers = {"X-Student-Id": str(uuid4())}
    created = await client.post("/api/v1/sessions", headers=headers, json={"subject_code": "math"})
    assert created.status_code == 201, created.text
    session_id = created.json()["id"]
    first = await client.post(f"/api/v1/sessions/{session_id}/messages", headers=headers, json={
        "content": "Teach fractions", "topic_code": "fractions",
    })
    assert first.status_code == 201, first.text
    fresh_app = create_app()
    fresh_app.dependency_overrides[session_application] = lambda: TutoringSessions(application.engine)
    async with AsyncClient(transport=ASGITransport(app=fresh_app), base_url="http://test") as next_client:
        resumed = await next_client.get(f"/api/v1/sessions/{session_id}", headers=headers)
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["current_topic_code"] == "fractions"
        assert resumed.json()["recent_messages"][0]["content"] == "Teach fractions"
        denied = await next_client.get(f"/api/v1/sessions/{session_id}", headers={"X-Student-Id": str(uuid4())})
        assert denied.status_code == 404
        forged = await next_client.post(f"/api/v1/sessions/{session_id}/messages", headers=headers, json={
            "content": "Test", "role": "assistant", "thread_id": "other",
        })
        assert forged.status_code == 422


@pytest.mark.parametrize("headers", [{}, {"X-Student-Id": "invalid"}])
async def test_api_requires_valid_development_identity(client, headers):
    response = await client.post("/api/v1/sessions", headers=headers, json={"subject_code": "math"})
    assert response.status_code == 422


async def test_production_rejects_spoofable_header(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    response = await client.post("/api/v1/sessions", headers={"X-Student-Id": str(uuid4())}, json={"subject_code": "math"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "development_identity_disabled"


@pytest.mark.asyncio(loop_factories=["selector"])
async def test_continuity_after_actual_process_restart(application, memory_engine, owned_session, migrated_database):
    student_id, session_id = owned_session
    await application.turn(student_id, session_id, TutoringTurn(content="First process", topic_code="fractions"))
    worker = r'''
import asyncio, json, os, sys
from uuid import UUID
from sqlalchemy.ext.asyncio import create_async_engine
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.domains.tutoring.schemas.sessions import TutoringTurn
async def main():
    engine = create_async_engine(sys.argv[1].replace('postgresql:', 'postgresql+psycopg:', 1))
    try:
        service = TutoringSessions(engine)
        student, session = UUID(sys.argv[2]), UUID(sys.argv[3])
        view = await service.resume(student, session)
        assert view.current_topic_code == 'fractions'
        assert view.recent_messages[0].content == 'First process'
        result = await service.turn(student, session, TutoringTurn(content='Second process'))
        assert result.current_topic_code == 'fractions'
        print(json.dumps({'continuity': 'passed', 'decision': result.decision.status}))
    finally:
        await engine.dispose()
asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop if os.name == 'nt' else None)
'''
    result = await asyncio.to_thread(subprocess.run, [
        sys.executable, "-c", worker, migrated_database, str(student_id), str(session_id),
    ], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["continuity"] == "passed"
    assert [message.content for message in (await application.resume(student_id, session_id)).recent_messages] == [
        "First process", "Second process",
    ]
