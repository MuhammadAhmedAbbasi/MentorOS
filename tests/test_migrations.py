"""Real Alembic rollback tests, exclusively on fresh disposable PostgreSQL databases."""

import asyncio
import json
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


def test_upgrade_redacts_legacy_checkpoint_content(migration_database):
    config, database_url = migration_database
    command.upgrade(config, "752f3d83b5a1")

    async def seed_legacy_checkpoint():
        connection = await asyncpg.connect(database_url)
        try:
            student_id, session_id = uuid4(), uuid4()
            await connection.execute("INSERT INTO students (id) VALUES ($1)", student_id)
            await connection.execute(
                "INSERT INTO subjects (id, code, name) VALUES ($1, 'legacy', 'Legacy')", uuid4(),
            )
            subject_id = await connection.fetchval("SELECT id FROM subjects WHERE code='legacy'")
            await connection.execute(
                "INSERT INTO tutoring_sessions (id, student_id, subject_id) VALUES ($1,$2,$3)",
                session_id, student_id, subject_id,
            )
            await connection.execute(
                "INSERT INTO messages (id,student_id,session_id,role,content) "
                "VALUES ($1,$2,$3,'student','legacy private student text')",
                uuid4(), student_id, session_id,
            )
            owner = f"{student_id}:{session_id}"
            await connection.execute(
                "INSERT INTO tutoring_checkpoint_threads (thread_id,student_id,session_id) VALUES ($1,$2,$3)",
                owner, student_id, session_id,
            )
            checkpoint_id = "legacy_checkpoint"
            checkpoint = {
                "v": 2, "id": checkpoint_id, "ts": "2026-01-01T00:00:00+00:00",
                "channel_versions": {"student_message": "1", "context": "1"},
                "channel_values": {"student_message": "legacy private student text", "context": True},
                "versions_seen": {}, "pending_sends": [],
            }
            await connection.execute(
                "INSERT INTO mentoros_checkpoints.checkpoints "
                "(thread_id,checkpoint_ns,checkpoint_id,checkpoint,type,metadata) "
                "VALUES ($1,'',$2,$3::jsonb,'msgpack','{}'::jsonb)",
                owner, checkpoint_id, json.dumps(checkpoint),
            )
            await connection.execute(
                "INSERT INTO mentoros_checkpoints.checkpoint_blobs "
                "(thread_id,checkpoint_ns,channel,version,type,blob) VALUES ($1,'','context','1','msgpack',$2)",
                owner, b"legacy private recent-message context",
            )
            await connection.execute(
                "INSERT INTO mentoros_checkpoints.checkpoint_writes "
                "(thread_id,checkpoint_ns,checkpoint_id,task_id,idx,channel,type,blob) "
                "VALUES ($1,'',$2,'task',0,'student_message','msgpack',$3), "
                "($1,'',$2,'task',1,'context','msgpack',$4)",
                owner, checkpoint_id, b"legacy private student text", b"legacy private recent-message context",
            )
        finally:
            await connection.close()

    asyncio.run(seed_legacy_checkpoint())
    command.upgrade(config, "head")

    async def assert_redacted():
        connection = await asyncpg.connect(database_url)
        try:
            checkpoint = json.loads(await connection.fetchval(
                "SELECT checkpoint FROM mentoros_checkpoints.checkpoints WHERE checkpoint_id='legacy_checkpoint'"
            ))
            assert checkpoint["channel_values"]["student_message"] is None
            assert checkpoint["channel_values"]["context"] is None
            assert await connection.fetchval(
                "SELECT count(*) FROM mentoros_checkpoints.checkpoint_blobs "
                "WHERE channel IN ('student_message','context')"
            ) == 0
            assert await connection.fetchval(
                "SELECT count(*) FROM mentoros_checkpoints.checkpoint_writes "
                "WHERE channel IN ('student_message','context')"
            ) == 0
            # Redaction affects checkpoint copies only; authoritative chat history remains.
            assert await connection.fetchval(
                "SELECT content FROM messages WHERE content LIKE 'legacy private%' LIMIT 1"
            ) == "legacy private student text"
        finally:
            await connection.close()

    asyncio.run(assert_redacted())


def test_mastery_migration_preserves_legacy_audit_without_inventing_evidence(migration_database):
    config, database_url = migration_database
    command.upgrade(config, "b6e72490d102")

    async def seed_legacy():
        connection = await asyncpg.connect(database_url)
        try:
            student, subject, topic, session, exercise, attempt, update = [uuid4() for _ in range(7)]
            await connection.execute("INSERT INTO students (id) VALUES ($1)", student)
            await connection.execute("INSERT INTO subjects (id,code,name) VALUES ($1,'legacy','Legacy')", subject)
            await connection.execute(
                "INSERT INTO topics (id,subject_id,code,name,difficulty,description) VALUES ($1,$2,'legacy','Legacy',5,'')",
                topic, subject,
            )
            await connection.execute(
                "INSERT INTO tutoring_sessions (id,student_id,subject_id) VALUES ($1,$2,$3)", session, student, subject,
            )
            await connection.execute(
                "INSERT INTO exercises (id,topic_id,question_text,answer_expression,difficulty,params) "
                "VALUES ($1,$2,'Legacy question','3',5,'{}')", exercise, topic,
            )
            await connection.execute(
                "INSERT INTO exercise_attempts (id,student_id,session_id,exercise_id,student_answer,result,hints_used) "
                "VALUES ($1,$2,$3,$4,'3','correct',0)", attempt, student, session, exercise,
            )
            await connection.execute(
                "INSERT INTO mastery_updates (id,student_id,topic_id,attempt_id,previous_score,new_score) "
                "VALUES ($1,$2,$3,$4,0,0.08)", update, student, topic, attempt,
            )
            return update
        finally:
            await connection.close()

    identity = asyncio.run(seed_legacy())
    command.upgrade(config, "head")
    command.check(config)

    async def verify():
        connection = await asyncpg.connect(database_url)
        try:
            audit = await connection.fetchrow("SELECT * FROM mastery_updates WHERE id=$1", identity)
            assert audit["policy_version"] == "legacy" and json.loads(audit["evidence"]) == {}
            assert str(audit["previous_score"]) == "0.000" and str(audit["new_score"]) == "0.080"
            assert audit["sequence"] > 0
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
