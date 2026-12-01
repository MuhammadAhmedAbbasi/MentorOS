"""Validated execution state, separate from the authoritative PostgreSQL learning model."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mentoros.domains.tutoring.schemas.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)
from mentoros.domains.tutoring.services.context import LearningContext


class TutoringState(BaseModel):
    """No answer keys, assessment claims, ORM records, or full histories belong here."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    student_id: UUID
    session_id: UUID
    subject_code: str = Field(min_length=1, max_length=64)
    student_message: str = Field(min_length=1, max_length=4000)
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    current_topic_code: str | None = None
    active_exercise_id: UUID | None = None

    context: LearningContext | None = None
    route: Route | None = None
    diagnostic_signal: DiagnosticSignal | None = None
    prerequisite_gaps: tuple[str, ...] = ()
    decision: Decision | None = None

    @field_validator("intent", mode="before")
    @classmethod
    def normalize_intent(cls, value: object) -> Intent:
        if not isinstance(value, str):
            return Intent.UNKNOWN
        try:
            return Intent(value)
        except ValueError:
            return Intent.UNKNOWN
