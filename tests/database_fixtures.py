"""Disposable PostgreSQL databases shared by integration tests."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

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



@pytest.fixture
def migrated_database(migration_database):
    config, database_url = migration_database
    command.upgrade(config, "head")
    return database_url
