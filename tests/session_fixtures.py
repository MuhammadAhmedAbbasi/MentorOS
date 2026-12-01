"""Shared disposable PostgreSQL sessions and development API fixtures."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from mentoros.api.routes.sessions import session_application
from mentoros.core.config import get_settings
from mentoros.domains.assessment.models import Exercise
from mentoros.domains.assessment.schemas import AssignExercise, Evaluation, Evaluator
from mentoros.domains.assessment.seed import seed_mathematics_exercises
from mentoros.domains.curriculum.data.mathematics import MATHEMATICS
from mentoros.domains.curriculum.seed import seed_subject
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.main import create_app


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
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[session_application] = lambda: application
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        get_settings.cache_clear()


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
