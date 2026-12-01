"""Real Alembic rollback tests, exclusively on fresh disposable PostgreSQL databases."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from mentoros.core.config import get_settings


@pytest.fixture
def migration_database(monkeypatch):
    original = make_url(os.environ.get(
        "TEST_DATABASE_URL", "postgresql+asyncpg://mentoros:mentoros@localhost:5433/mentoros_test"
    ))
    admin_url = original.set(drivername="postgresql", database="postgres").render_as_string(
        hide_password=False
    )
    name = f"mentoros_migration_{uuid4().hex}"

    async def create():
        connection = await asyncpg.connect(admin_url, timeout=3)
        try:
            await connection.execute(f'CREATE DATABASE "{name}"')
        finally:
            await connection.close()

    async def drop():
        connection = await asyncpg.connect(admin_url, timeout=3)
        try:
            # Only this fixture's freshly generated identifier can reach DROP DATABASE.
            await connection.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        finally:
            await connection.close()

    try:
        asyncio.run(create())
    except (OSError, TimeoutError) as error:
        if os.environ.get("CI", "").lower() in {"1", "true"}:
            pytest.fail(f"migration test database unavailable in CI: {error}")
        pytest.skip(f"migration test database unavailable: {error}")
    database_url = original.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        yield config, database_url.replace("postgresql+asyncpg:", "postgresql:", 1)
    finally:
        get_settings.cache_clear()
        asyncio.run(drop())


def test_migrations_round_trip_without_schema_drift(migration_database):
    config, _ = migration_database
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "050886459566")
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)


def test_duplicate_subject_topic_codes_block_rollback_atomically(migration_database):
    config, database_url = migration_database
    command.upgrade(config, "head")

    async def seed_duplicates():
        connection = await asyncpg.connect(database_url)
        try:
            for subject_code in ("synthetic_a", "synthetic_b"):
                subject_id = uuid4()
                await connection.execute(
                    "INSERT INTO subjects (id, code, name) VALUES ($1, $2, $2)",
                    subject_id, subject_code,
                )
                await connection.execute(
                    "INSERT INTO topics (id, subject_id, code, name, difficulty, description) "
                    "VALUES ($1, $2, 'shared_code', 'Synthetic topic', 1, '')",
                    uuid4(), subject_id,
                )
        finally:
            await connection.close()

    asyncio.run(seed_duplicates())
    with pytest.raises(IntegrityError, match="uq_topics_code"):
        command.downgrade(config, "050886459566")
    # PostgreSQL transactional DDL preserves the upgraded schema on failure.
    command.check(config)
