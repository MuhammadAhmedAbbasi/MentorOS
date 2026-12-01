"""Independent misconception evidence and owned structured events.

Revision ID: d8c124b73052
Revises: c7a91d582e40

Legacy misconception summaries remain unchanged but are not confirmed without
the new evidence ledger. Session deletion now cascades its learning events.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d8c124b73052"
down_revision = "c7a91d582e40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("exercise_attempts", sa.Column("misconception_codes", postgresql.JSONB(), server_default="[]", nullable=False))
    op.add_column("exercise_attempts", sa.Column("detector_version", sa.Text(), nullable=True))
    op.create_unique_constraint("uq_attempts_owner_exercise", "exercise_attempts", ["student_id", "id", "exercise_id"])
    op.create_unique_constraint("uq_misconceptions_topic_identity", "misconceptions", ["topic_id", "id"])
    op.create_foreign_key(
        "fk_student_misconceptions_topic_catalog", "student_misconceptions", "misconceptions",
        ["topic_id", "misconception_id"], ["topic_id", "id"], ondelete="CASCADE",
    )
    op.create_table(
        "misconception_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("topic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("misconception_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("detector_version", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["student_id", "attempt_id", "exercise_id"],
            ["exercise_attempts.student_id", "exercise_attempts.id", "exercise_attempts.exercise_id"],
            ondelete="CASCADE", name="fk_observations_attempt_owner",
        ),
        sa.ForeignKeyConstraint(
            ["topic_id", "misconception_id"], ["misconceptions.topic_id", "misconceptions.id"],
            ondelete="CASCADE", name="fk_observations_topic_catalog",
        ),
        sa.UniqueConstraint("student_id", "misconception_id", "exercise_id", name="uq_observations_independent_exercise"),
        sa.UniqueConstraint("attempt_id", "misconception_id", name="uq_observations_attempt_catalog"),
    )
    op.create_index("ix_observations_student_topic", "misconception_observations", ["student_id", "topic_id"])
    op.drop_constraint(op.f("fk_learning_events_session_id_tutoring_sessions"), "learning_events", type_="foreignkey")
    op.create_foreign_key(
        "fk_learning_events_student_session", "learning_events", "tutoring_sessions",
        ["student_id", "session_id"], ["student_id", "id"], ondelete="CASCADE",
    )
    op.create_index("ix_learning_events_student_id_id", "learning_events", ["student_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_learning_events_student_id_id", table_name="learning_events")
    op.drop_constraint("fk_learning_events_student_session", "learning_events", type_="foreignkey")
    op.create_foreign_key(
        op.f("fk_learning_events_session_id_tutoring_sessions"), "learning_events", "tutoring_sessions",
        ["session_id"], ["id"], ondelete="SET NULL",
    )
    op.drop_table("misconception_observations")
    op.drop_constraint("fk_student_misconceptions_topic_catalog", "student_misconceptions", type_="foreignkey")
    op.drop_constraint("uq_misconceptions_topic_identity", "misconceptions", type_="unique")
    op.drop_constraint("uq_attempts_owner_exercise", "exercise_attempts", type_="unique")
    op.drop_column("exercise_attempts", "detector_version")
    op.drop_column("exercise_attempts", "misconception_codes")
