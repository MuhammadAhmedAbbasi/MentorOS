"""Validated execution state, separate from backend-owned learning records."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mentoros_ai.assessment.schemas import AssessmentRecord
from mentoros_ai.contracts.context import LearningContext
from mentoros_ai.contracts.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)
from mentoros_ai.contracts.learning_events import EventProposal
from mentoros_ai.contracts.tutoring import TeachingContent


class TutoringState(BaseModel):
    """Public assessment metadata only; no answer keys, ORM records, or full histories."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    student_id: UUID
    session_id: UUID
    subject_code: str = Field(min_length=1, max_length=64)
    # Turn-scoped input is present only while the graph runs with no checkpointer.
    student_message: str | None = Field(default=None, max_length=4000)
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    current_topic_code: str | None = None
    active_exercise_id: UUID | None = None

    # Recent context is reloaded through the adapter for each turn, never checkpointed.
    context: LearningContext | None = None
    route: Route | None = None
    diagnostic_signal: DiagnosticSignal | None = None
    prerequisite_gaps: tuple[str, ...] = ()
    decision: Decision | None = None
    assessment: AssessmentRecord | None = None
    event_proposals: tuple[EventProposal, ...] = ()
    snapshot_version: str | None = None
    teaching_response: TeachingContent | None = None

    @field_validator("intent", mode="before")
    @classmethod
    def normalize_intent(cls, value: object) -> Intent:
        if not isinstance(value, str):
            return Intent.UNKNOWN
        try:
            return Intent(value)
        except ValueError:
            return Intent.UNKNOWN
