"""Bounded event metadata and confidence-gated misconception views."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from mentoros.domains.memory.schemas import MemorySchema


class AttemptEventPayload(MemorySchema):
    attempt_id: UUID
    topic_id: UUID
    result: Literal["correct", "incorrect", "ambiguous"]
    mastery_update_id: UUID
    policy_version: str


class MasteryEventPayload(MemorySchema):
    attempt_id: UUID
    topic_id: UUID
    mastery_update_id: UUID
    previous_score: Decimal
    new_score: Decimal
    policy_version: str


class ObservationEventPayload(MemorySchema):
    attempt_id: UUID
    topic_id: UUID
    observation_id: UUID
    # No label or description: internal hypotheses are not surfaced to the student.
    misconception_id: UUID
    detector_version: str


class ConfirmedMisconception(MemorySchema):
    misconception_id: UUID
    code: str
    description: str
    confidence: Decimal = Field(ge=0, le=1)
    independent_exercises: int = Field(ge=2)
    first_seen_at: datetime
    last_seen_at: datetime


class MisconceptionMemory(MemorySchema):
    topic_id: UUID
    topic_code: str
    confirmed: tuple[ConfirmedMisconception, ...]
    # Simple keyset pagination; no unconfirmed rows returned.
    next_after_id: UUID | None


class LearningEventRecord(MemorySchema):
    id: int
    event_type: Literal["attempt_evaluated", "mastery_updated"]
    session_id: UUID | None
    payload: AttemptEventPayload | MasteryEventPayload
    created_at: datetime


class LearningEventPage(MemorySchema):
    events: tuple[LearningEventRecord, ...]
    next_before_id: int | None
