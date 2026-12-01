"""Read-only context boundary. Persistence and authorization arrive with session services."""

from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class MasteryEvidence(ContextModel):
    score: float = Field(ge=0, le=1, allow_inf_nan=False)
    attempts_count: int = Field(ge=0)


class PrerequisiteContext(ContextModel):
    topic_code: str = Field(min_length=1)
    mastery: MasteryEvidence | None = None


class MisconceptionEvidence(ContextModel):
    code: str
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    evidence_count: int = Field(ge=1)


class RecentMessage(ContextModel):
    role: Literal["student", "assistant"]
    content: str = Field(max_length=1000)


class ContextRequest(ContextModel):
    student_id: UUID
    session_id: UUID
    subject_code: str = Field(min_length=1, max_length=64)
    topic_code: str | None = None
    active_exercise_id: UUID | None = None


class LearningContext(ContextModel):
    """Minimal, scoped snapshots; a score without attempts is not mastery evidence."""

    student_id: UUID
    session_id: UUID
    subject_code: str
    topic_code: str | None = None
    topic_id: UUID | None = None
    mastery: MasteryEvidence | None = None
    prerequisites: tuple[PrerequisiteContext, ...] = ()
    misconceptions: tuple[MisconceptionEvidence, ...] = Field(default=(), max_length=3)
    recent_messages: tuple[RecentMessage, ...] = Field(default=(), max_length=6)

    @model_validator(mode="after")
    def topic_required_for_evidence(self) -> "LearningContext":
        if (self.mastery is not None or self.prerequisites) and not self.topic_code:
            raise ValueError("Topic evidence requires a resolved topic_code")
        return self


class ContextLoader(Protocol):
    async def load(self, request: ContextRequest) -> LearningContext:
        """Return authorized, student/session/subject-scoped context, or raise.

        Implementations must validate session ownership and exercise membership.
        IDs supplied by a caller are not authorization. No writes are allowed here.
        """
        ...
