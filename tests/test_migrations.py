"""Real Alembic rollback tests, exclusively on fresh disposable PostgreSQL databases."""

import asyncio
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from mentoros.infrastructure.database.checkpoints import transactional_saver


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


def test_existing_messages_receive_stable_sequences(migration_database):
    config, database_url = migration_database
    command.upgrade(config, "36aa5d9d7496")

    async def create_history():
        connection = await asyncpg.connect(database_url)
        try:
            student_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
            await connection.execute(
                "INSERT INTO students (id) VALUES ($1)", student_id,
            )
            await connection.execute(
                "INSERT INTO subjects (id, code, name) VALUES ($1, 'legacy', 'Legacy')", subject_id,
            )
            await connection.execute(
                "INSERT INTO tutoring_sessions (id, student_id, subject_id) VALUES ($1, $2, $3)",
                session_id, student_id, subject_id,
            )
            for content in ("first", "second", "third"):
                await connection.execute(
                    "INSERT INTO messages (id, student_id, session_id, role, content) "
                    "VALUES ($1, $2, $3, 'student', $4)",
                    uuid4(), student_id, session_id, content,
                )
        finally:
            await connection.close()

    asyncio.run(create_history())
    command.upgrade(config, "head")

    async def verify():
        connection = await asyncpg.connect(database_url)
        try:
            sequences = await connection.fetch(
                "SELECT sequence, content FROM messages ORDER BY sequence",
            )
            assert [row["content"] for row in sequences] == ["first", "second", "third"]
            assert len({row["sequence"] for row in sequences}) == 3
        finally:
            await connection.close()

    asyncio.run(verify())


@pytest.mark.asyncio(loop_factories=["selector"])
async def test_installed_checkpointer_matches_migrated_schema(migrated_database):
    database_url = migrated_database.replace("postgresql:", "postgresql+psycopg:", 1)
    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as connection:
            saver = await transactional_saver(connection)
            # setup must find every frozen library migration already represented by Alembic.
            await saver.setup()
            version = await connection.scalar(text(
                "SELECT max(v) FROM mentoros_checkpoints.checkpoint_migrations"
            ))
            assert version == len(saver.MIGRATIONS) - 1
    finally:
        await engine.dispose()
