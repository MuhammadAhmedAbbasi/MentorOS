"""Typed proposals only. Java supplies event identity, sequence and durable commit."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from mentoros_ai.contracts.base import Code, Contract


class AttemptProposal(Contract):
    event_type: Literal["attempt_evaluated"] = "attempt_evaluated"
    student_id: UUID
    session_id: UUID
    topic_id: UUID
    attempt_id: UUID
    submission_id: UUID
    result: Literal["correct", "incorrect", "ambiguous"]
    evaluator_version: Literal["restricted-sympy-v1"] = "restricted-sympy-v1"
    idempotency_key: str


class MasteryProposal(Contract):
    event_type: Literal["mastery_updated"] = "mastery_updated"
    student_id: UUID
    session_id: UUID
    topic_id: UUID
    attempt_id: UUID
    previous_score: Decimal
    new_score: Decimal
    policy_version: Literal["heuristic-v1"] = "heuristic-v1"
    idempotency_key: str


class ObservationProposal(Contract):
    event_type: Literal["misconception_observed"] = "misconception_observed"
    student_id: UUID
    session_id: UUID
    topic_id: UUID
    attempt_id: UUID
    exercise_id: UUID
    code: Code
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    visibility: Literal["internal"] = "internal"
    idempotency_key: str


EventProposal = AttemptProposal | MasteryProposal | ObservationProposal
