"""Typed audit and learning-progress views; no private answer or conversation text."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from mentoros.domains.memory.schemas import MemorySchema


class ScoringEvidence(MemorySchema):
    result: Literal["correct", "incorrect", "ambiguous"]
    difficulty: int = Field(ge=1, le=10)
    hints_used: int = Field(ge=0)
    attempted_at: datetime
    previous_attempt_at: datetime | None
    attempts_count_before: int = Field(ge=0)
    attempts_count_after: int = Field(ge=0)
    last_attempt_at_after: datetime | None
    base_delta: Decimal
    difficulty_weight: Decimal
    hint_weight: Decimal
    recency_weight: Decimal
    raw_delta: Decimal


class MasteryChange(MemorySchema):
    update_id: UUID
    attempt_id: UUID
    topic_id: UUID
    previous_score: Decimal = Field(ge=0, le=1)
    new_score: Decimal = Field(ge=0, le=1)
    applied_delta: Decimal
    attempts_count: int | None
    last_attempt_at: datetime | None
    policy_version: str


class MasteryAudit(MasteryChange):
    sequence: int
    created_at: datetime
    evidence: ScoringEvidence | None


class TopicProgress(MemorySchema):
    topic_id: UUID
    topic_code: str
    mastery_score: Decimal | None
    attempts_count: int
    last_attempt_at: datetime | None


class ProgressHistory(MemorySchema):
    topic_id: UUID
    topic_code: str
    entries: tuple[MasteryAudit, ...]
    next_before_sequence: int | None
