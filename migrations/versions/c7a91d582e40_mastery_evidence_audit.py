"""Versioned mastery evidence, ordered audit history, and attempt ownership.

Revision ID: c7a91d582e40
Revises: b6e72490d102

Existing audit rows are marked legacy; no history is fabricated or backfilled.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "c7a91d582e40"
down_revision = "b6e72490d102"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_attempts_student_id", "exercise_attempts", ["student_id", "id"])
    op.add_column("mastery_updates", sa.Column("sequence", sa.BigInteger(), sa.Identity(), nullable=False))
    op.create_unique_constraint("uq_mastery_updates_sequence", "mastery_updates", ["sequence"])
    op.add_column("mastery_updates", sa.Column("policy_version", sa.Text(), server_default="legacy", nullable=False))
    op.add_column("mastery_updates", sa.Column("evidence", postgresql.JSONB(), server_default="{}", nullable=False))
    op.create_index("ix_mastery_updates_student_topic_sequence", "mastery_updates", ["student_id", "topic_id", "sequence"])
    op.create_check_constraint("previous_score_range", "mastery_updates", "previous_score BETWEEN 0 AND 1")
    op.create_check_constraint("new_score_range", "mastery_updates", "new_score BETWEEN 0 AND 1")
    op.create_check_constraint("attempts_non_negative", "student_topic_mastery", "attempts_count >= 0")
    op.create_foreign_key(
        "fk_mastery_updates_student_attempt", "mastery_updates", "exercise_attempts",
        ["student_id", "attempt_id"], ["student_id", "id"], ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_mastery_updates_student_attempt", "mastery_updates", type_="foreignkey")
    op.drop_constraint(op.f("ck_student_topic_mastery_attempts_non_negative"), "student_topic_mastery", type_="check")
    op.drop_constraint(op.f("ck_mastery_updates_new_score_range"), "mastery_updates", type_="check")
    op.drop_constraint(op.f("ck_mastery_updates_previous_score_range"), "mastery_updates", type_="check")
    op.drop_index("ix_mastery_updates_student_topic_sequence", table_name="mastery_updates")
    op.drop_constraint("uq_mastery_updates_sequence", "mastery_updates", type_="unique")
    for column in ("evidence", "policy_version", "sequence"):
        op.drop_column("mastery_updates", column)
    op.drop_constraint("uq_attempts_student_id", "exercise_attempts", type_="unique")
