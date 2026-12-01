"""Ordered messages and owned LangGraph PostgreSQL checkpoint storage.

Revision ID: 752f3d83b5a1
Revises: 36aa5d9d7496

Checkpoint DDL is frozen from langgraph-checkpoint-postgres 3.2.1 (versions 0–9).
The library uses an isolated schema; application-owned FKs cascade student deletion.
Do not call saver.setup() at request time. Changes to the supported saver schema
must be reviewed and introduced as a new Alembic revision.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "752f3d83b5a1"
down_revision = "36aa5d9d7496"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("sequence", sa.BigInteger(), sa.Identity(), nullable=False))
    op.create_unique_constraint("uq_messages_sequence", "messages", ["sequence"])
    op.create_index(
        "ix_messages_student_session_sequence", "messages", ["student_id", "session_id", "sequence"],
    )
    op.create_table(
        "tutoring_checkpoint_threads",
        sa.Column("thread_id", sa.Text(), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.UniqueConstraint("student_id", "session_id", name="uq_tutoring_checkpoint_threads_student_id"),
        sa.ForeignKeyConstraint(
            ["student_id", "session_id"], ["tutoring_sessions.student_id", "tutoring_sessions.id"],
            ondelete="CASCADE", name="fk_checkpoint_threads_student_session",
        ),
    )
    op.execute("""
        INSERT INTO tutoring_checkpoint_threads (thread_id, student_id, session_id)
        SELECT student_id::text || ':' || id::text, student_id, id FROM tutoring_sessions
    """)
    op.execute("CREATE SCHEMA mentoros_checkpoints")
    op.execute("CREATE TABLE mentoros_checkpoints.checkpoint_migrations (v INTEGER PRIMARY KEY)")
    op.execute("""
        CREATE TABLE mentoros_checkpoints.checkpoints (
            thread_id TEXT NOT NULL REFERENCES public.tutoring_checkpoint_threads(thread_id) ON DELETE CASCADE,
            checkpoint_ns TEXT NOT NULL DEFAULT '', checkpoint_id TEXT NOT NULL,
            parent_checkpoint_id TEXT, type TEXT, checkpoint JSONB NOT NULL,
            metadata JSONB NOT NULL DEFAULT '{}',
            PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
        )
    """)
    op.execute("""
        CREATE TABLE mentoros_checkpoints.checkpoint_blobs (
            thread_id TEXT NOT NULL REFERENCES public.tutoring_checkpoint_threads(thread_id) ON DELETE CASCADE,
            checkpoint_ns TEXT NOT NULL DEFAULT '', channel TEXT NOT NULL, version TEXT NOT NULL,
            type TEXT NOT NULL, blob BYTEA,
            PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
        )
    """)
    op.execute("""
        CREATE TABLE mentoros_checkpoints.checkpoint_writes (
            thread_id TEXT NOT NULL REFERENCES public.tutoring_checkpoint_threads(thread_id) ON DELETE CASCADE,
            checkpoint_ns TEXT NOT NULL DEFAULT '', checkpoint_id TEXT NOT NULL, task_id TEXT NOT NULL,
            idx INTEGER NOT NULL, channel TEXT NOT NULL, type TEXT, blob BYTEA NOT NULL,
            task_path TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
        )
    """)
    for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
        op.execute(f"CREATE INDEX {table}_thread_id_idx ON mentoros_checkpoints.{table} (thread_id)")
    op.execute("INSERT INTO mentoros_checkpoints.checkpoint_migrations (v) SELECT generate_series(0, 9)")


def downgrade() -> None:
    # Only the known, application-owned tables are dropped; unrelated objects block DROP SCHEMA.
    for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints", "checkpoint_migrations"):
        op.execute(f"DROP TABLE mentoros_checkpoints.{table}")
    op.execute("DROP SCHEMA mentoros_checkpoints")
    op.drop_table("tutoring_checkpoint_threads")
    op.drop_index("ix_messages_student_session_sequence", table_name="messages")
    op.drop_constraint("uq_messages_sequence", "messages", type_="unique")
    op.drop_column("messages", "sequence")
