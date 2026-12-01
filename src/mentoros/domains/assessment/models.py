"""Assessment: exercises and student attempts.

`exercise_attempts` is the authoritative event source for mastery updates.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from mentoros.infrastructure.database.engine import Base
from mentoros.infrastructure.database.mixins import created_at, uuid_pk


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint("difficulty BETWEEN 1 AND 10", name="difficulty_range"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    question_text: Mapped[str] = mapped_column(Text)
    # Canonical answer in the restricted assessment grammar. Never sent to the student.
    answer_expression: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    # Day 6 accepts only the configured numeric assignment variable; no arbitrary options.
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class ExerciseAttempt(Base):
    __tablename__ = "exercise_attempts"
    __table_args__ = (
        UniqueConstraint("student_id", "id", "exercise_id", name="uq_attempts_owner_exercise"),
        UniqueConstraint("student_id", "id", name="uq_attempts_student_id"),
        UniqueConstraint("student_id", "submission_id", name="uq_attempts_student_submission"),
        ForeignKeyConstraint(
            ["student_id", "session_id", "assignment_id", "exercise_id"],
            ["exercise_assignments.student_id", "exercise_assignments.session_id",
             "exercise_assignments.id", "exercise_assignments.exercise_id"],
            ondelete="CASCADE", name="fk_attempts_assignment_ownership",
        ),
        CheckConstraint(
            "result IN ('correct', 'incorrect', 'ambiguous')", name="result_values"
        ),
        CheckConstraint("hints_used >= 0", name="hints_non_negative"),
        # Compound FK: session_id must belong to this attempt's student.
        ForeignKeyConstraint(
            ["student_id", "session_id"],
            ["tutoring_sessions.student_id", "tutoring_sessions.id"],
            ondelete="CASCADE",
            name="fk_exercise_attempts_student_session",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    # Nullable only for attempts created before Day 6.
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    submission_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    evaluation_reason: Mapped[str | None] = mapped_column(Text)
    misconception_codes: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    detector_version: Mapped[str | None] = mapped_column(Text)
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="RESTRICT"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), index=True
    )
    student_answer: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = created_at()


class ExerciseAssignment(Base):
    """An owned question assignment; reference answers remain in the exercise table."""

    __tablename__ = "exercise_assignments"
    __table_args__ = (
        UniqueConstraint("student_id", "session_id", "id", "exercise_id", name="uq_assignment_owner_exercise"),
        ForeignKeyConstraint(
            ["student_id", "session_id"],
            ["tutoring_sessions.student_id", "tutoring_sessions.id"],
            ondelete="CASCADE", name="fk_assignments_student_session",
        ),
        Index("uq_assignment_active_session", "session_id", unique=True, postgresql_where=text("completed_at IS NULL")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
