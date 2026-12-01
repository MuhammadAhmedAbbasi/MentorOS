"""fix topic uniqueness, compound FK ownership, session constraint

Revision ID: 36aa5d9d7496
Revises: 050886459566
Create Date: 2026-11-23 10:32:47.239087

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '36aa5d9d7496'
down_revision: str | Sequence[str] | None = '050886459566'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create the unique constraint on tutoring_sessions FIRST so compound FKs can reference it.
    op.create_unique_constraint('uq_tutoring_sessions_student_id', 'tutoring_sessions', ['student_id', 'id'])
    # Drop old single-column FKs, add compound FKs that enforce session ownership.
    op.drop_constraint(op.f('fk_exercise_attempts_session_id_tutoring_sessions'), 'exercise_attempts', type_='foreignkey')
    op.create_foreign_key('fk_exercise_attempts_student_session', 'exercise_attempts', 'tutoring_sessions', ['student_id', 'session_id'], ['student_id', 'id'], ondelete='CASCADE')
    op.drop_constraint(op.f('fk_messages_session_id_tutoring_sessions'), 'messages', type_='foreignkey')
    op.create_foreign_key('fk_messages_student_session', 'messages', 'tutoring_sessions', ['student_id', 'session_id'], ['student_id', 'id'], ondelete='CASCADE')
    # Replace global topic code uniqueness with per-subject uniqueness.
    op.drop_constraint(op.f('uq_topics_code'), 'topics', type_='unique')
    op.create_unique_constraint('uq_topics_subject_code', 'topics', ['subject_id', 'code'])


def downgrade() -> None:
    """Restore the old schema; duplicate topic codes across subjects block rollback."""
    op.drop_constraint('uq_topics_subject_code', 'topics', type_='unique')
    op.create_unique_constraint(op.f('uq_topics_code'), 'topics', ['code'], postgresql_nulls_not_distinct=False)
    op.drop_constraint('fk_messages_student_session', 'messages', type_='foreignkey')
    op.create_foreign_key(op.f('fk_messages_session_id_tutoring_sessions'), 'messages', 'tutoring_sessions', ['session_id'], ['id'], ondelete='CASCADE')
    op.drop_constraint('fk_exercise_attempts_student_session', 'exercise_attempts', type_='foreignkey')
    op.create_foreign_key(op.f('fk_exercise_attempts_session_id_tutoring_sessions'), 'exercise_attempts', 'tutoring_sessions', ['session_id'], ['id'], ondelete='CASCADE')
    # Both dependent compound FKs must be removed before their referenced key.
    op.drop_constraint('uq_tutoring_sessions_student_id', 'tutoring_sessions', type_='unique')
