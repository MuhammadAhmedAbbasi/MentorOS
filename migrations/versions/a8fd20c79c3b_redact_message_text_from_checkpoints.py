"""Redact student input and recent-message context from persisted graph checkpoints.

Revision ID: a8fd20c79c3b
Revises: 752f3d83b5a1

Day 5 initially checkpointed the full tutoring state. Message text is authoritative
in `public.messages`; delete its checkpoint copies as part of this migration.
"""

from alembic import op

revision = "a8fd20c79c3b"
down_revision = "752f3d83b5a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE mentoros_checkpoints.checkpoints
        SET checkpoint = jsonb_set(
            jsonb_set(checkpoint, '{channel_values,student_message}', 'null'::jsonb, true),
            '{channel_values,context}', 'null'::jsonb, true
        )
        WHERE checkpoint ? 'channel_values'
    """)
    op.execute("""
        DELETE FROM mentoros_checkpoints.checkpoint_blobs
        WHERE channel IN ('student_message', 'context')
    """)
    op.execute("""
        DELETE FROM mentoros_checkpoints.checkpoint_writes
        WHERE channel IN ('student_message', 'context')
    """)


def downgrade() -> None:
    # Redaction is irreversible by design; the original content remains in messages.
    pass
