"""Validated execution state, separate from the authoritative PostgreSQL learning model."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mentoros.domains.assessment.schemas import AssessmentRecord
from mentoros.domains.tutoring.schemas.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)
from mentoros.domains.tutoring.services.context import LearningContext


class TutoringState(BaseModel):
    """Public assessment metadata only; no answer keys, ORM records, or full histories."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    student_id: UUID
    session_id: UUID
    subject_code: str = Field(min_length=1, max_length=64)
    # Turn-scoped input is present only while the graph runs and is redacted by the saver.
    student_message: str | None = Field(default=None, max_length=4000)
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    current_topic_code: str | None = None
    active_exercise_id: UUID | None = None

    # Recent context is loaded from PostgreSQL for each turn, never checkpointed.
    context: LearningContext | None = None
    route: Route | None = None
    diagnostic_signal: DiagnosticSignal | None = None
    prerequisite_gaps: tuple[str, ...] = ()
    decision: Decision | None = None
    assessment: AssessmentRecord | None = None
    mastery_update_id: UUID | None = None

    @field_validator("intent", mode="before")
    @classmethod
    def normalize_intent(cls, value: object) -> Intent:
        if not isinstance(value, str):
            return Intent.UNKNOWN
        try:
            return Intent(value)
        except ValueError:
            return Intent.UNKNOWN
