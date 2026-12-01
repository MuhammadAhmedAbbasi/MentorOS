"""Owned exercise assignments and idempotent answer submissions.

Revision ID: b6e72490d102
Revises: a8fd20c79c3b
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b6e72490d102"
down_revision = "a8fd20c79c3b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exercise_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["exercise_id"], ["exercises.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["student_id", "session_id"], ["tutoring_sessions.student_id", "tutoring_sessions.id"],
            ondelete="CASCADE", name="fk_assignments_student_session",
        ),
        sa.UniqueConstraint("student_id", "session_id", "id", "exercise_id", name="uq_assignment_owner_exercise"),
    )
    op.create_index(
        "uq_assignment_active_session", "exercise_assignments", ["session_id"],
        unique=True, postgresql_where=sa.text("completed_at IS NULL"),
    )
    op.add_column("exercise_attempts", sa.Column("assignment_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("exercise_attempts", sa.Column("submission_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("exercise_attempts", sa.Column("evaluation_reason", sa.Text(), nullable=True))
    op.create_unique_constraint("uq_attempts_student_submission", "exercise_attempts", ["student_id", "submission_id"])
    op.create_foreign_key(
        "fk_attempts_assignment_ownership", "exercise_attempts", "exercise_assignments",
        ["student_id", "session_id", "assignment_id", "exercise_id"],
        ["student_id", "session_id", "id", "exercise_id"], ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_attempts_assignment_ownership", "exercise_attempts", type_="foreignkey")
    op.drop_constraint("uq_attempts_student_submission", "exercise_attempts", type_="unique")
    for column in ("evaluation_reason", "submission_id", "assignment_id"):
        op.drop_column("exercise_attempts", column)
    op.drop_index("uq_assignment_active_session", table_name="exercise_assignments")
    op.drop_table("exercise_assignments")
