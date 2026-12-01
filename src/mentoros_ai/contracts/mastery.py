"""Inputs are backend-authorized snapshots; outputs are proposed calculations."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from mentoros_ai.contracts.base import Contract, Count, Operation, ProposalResponse
from mentoros_ai.contracts.learning_events import MasteryProposal


class MasteryRequest(Operation):
    attempt_id: UUID
    previous_score: Decimal = Field(ge=0, le=1, max_digits=4, decimal_places=3)
    attempts_count: Count
    result: Literal["correct", "incorrect", "ambiguous"]
    difficulty: int = Field(ge=1, le=10, strict=True)
    hints_used: Count
    attempted_at: AwareDatetime
    previous_attempt_at: AwareDatetime | None = None


class CalculationDetails(Contract):
    new_score: Decimal
    applied_delta: Decimal
    raw_delta: Decimal
    base_delta: Decimal
    difficulty_weight: Decimal
    hint_weight: Decimal
    recency_weight: Decimal


class MasteryResponse(ProposalResponse):
    policy_version: Literal["heuristic-v1"] = "heuristic-v1"
    calculation: CalculationDetails
    attempts_count_after: Count
    last_attempt_at_after: datetime | None
    event_proposals: tuple[MasteryProposal, ...]
