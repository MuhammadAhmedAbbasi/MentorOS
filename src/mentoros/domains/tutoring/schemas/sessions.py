"""Session-aware decision API. Clients cannot inject state, answer keys, or message roles."""

from uuid import UUID

from pydantic import Field

from mentoros.domains.assessment.schemas import AssessmentRecord
from mentoros.domains.memory.mastery_schemas import MasteryChange
from mentoros.domains.memory.schemas import MemorySchema, MessageInput, MessageRecord, SessionRecord
from mentoros.domains.tutoring.schemas.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)


class TutoringTurn(MessageInput):
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    topic_code: str | None = Field(default=None, min_length=1, max_length=128)


class AnswerResult(AssessmentRecord):
    # None only for historical Day 6 submissions without a Day 7 audit entry.
    mastery: MasteryChange | None = None


class SessionView(MemorySchema):
    session: SessionRecord
    recent_messages: tuple[MessageRecord, ...]
    current_topic_code: str | None = None
    active_exercise_id: UUID | None = None
    active_assignment_id: UUID | None = None


class TurnResult(MemorySchema):
    session_id: UUID
    message: MessageRecord
    current_topic_code: str | None
    route: Route
    diagnostic_signal: DiagnosticSignal | None
    decision: Decision
