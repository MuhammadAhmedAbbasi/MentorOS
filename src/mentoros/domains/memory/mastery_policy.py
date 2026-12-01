"""Versioned, deterministic evidence scoring. No LLM, storage, or system-clock reads."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal

POLICY_VERSION = "heuristic-v1"
SCORE_QUANTUM = Decimal("0.001")
Result = Literal["correct", "incorrect", "ambiguous"]


@dataclass(frozen=True)
class Calculation:
    new_score: Decimal
    applied_delta: Decimal
    raw_delta: Decimal
    base_delta: Decimal
    difficulty_weight: Decimal
    hint_weight: Decimal
    recency_weight: Decimal


def calculate_mastery(
    previous_score: Decimal, result: Result, difficulty: int, hints_used: int,
    attempted_at: datetime, previous_attempt_at: datetime | None,
) -> Calculation:
    if not isinstance(previous_score, Decimal) or not previous_score.is_finite() or not 0 <= previous_score <= 1:
        raise ValueError("Mastery score must be a finite Decimal between 0 and 1")
    if result not in {"correct", "incorrect", "ambiguous"}:
        raise ValueError("Unknown assessment result")
    if not 1 <= difficulty <= 10 or hints_used < 0:
        raise ValueError("Invalid difficulty or hint count")
    for timestamp in (attempted_at, previous_attempt_at):
        if timestamp is not None and timestamp.utcoffset() is None:
            raise ValueError("Evidence timestamps must be timezone-aware")
    with localcontext() as context:
        context.prec = 28
        base = {"correct": Decimal("0.08"), "incorrect": Decimal("-0.04"), "ambiguous": Decimal(0)}[result]
        difficulty_weight = Decimal("0.75") if difficulty <= 3 else Decimal("1.25") if difficulty >= 8 else Decimal(1)
        hint_weight = Decimal(1) / (1 + hints_used)
        # A spaced correct answer earns a modest boost. A gap does not amplify penalties.
        spaced_correct = (
            result == "correct" and previous_attempt_at is not None
            and attempted_at - previous_attempt_at > timedelta(days=7)
        )
        recency_weight = Decimal("1.1") if spaced_correct else Decimal(1)
        raw_delta = base * difficulty_weight * hint_weight * recency_weight
        new_score = min(Decimal(1), max(Decimal(0), previous_score + raw_delta))
        new_score = new_score.quantize(SCORE_QUANTUM, rounding=ROUND_HALF_UP)
        return Calculation(
            new_score=new_score, applied_delta=new_score - previous_score, raw_delta=raw_delta,
            base_delta=base, difficulty_weight=difficulty_weight,
            hint_weight=hint_weight, recency_weight=recency_weight,
        )
