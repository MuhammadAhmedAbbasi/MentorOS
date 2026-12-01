"""Verified means attested by the authenticated backend, never a browser assertion."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from mentoros_ai.assessment.schemas import Evaluation
from mentoros_ai.contracts.assessment import PATTERN_TOPICS
from mentoros_ai.contracts.base import Code, Contract, Operation, ProposalResponse
from mentoros_ai.contracts.learning_events import ObservationProposal

PatternCode = Literal["add_numerators_and_denominators", "partial_distribution"]


class VerifiedObservation(Contract):
    student_id: UUID
    session_id: UUID
    subject_code: Literal["math"]
    topic_id: UUID
    topic_code: Code
    exercise_id: UUID
    attempt_id: UUID
    code: PatternCode
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    result: Literal["incorrect"] = "incorrect"
    observed_at: AwareDatetime

    @model_validator(mode="after")
    def catalog_scope(self) -> "VerifiedObservation":
        if PATTERN_TOPICS[self.code] != self.topic_code:
            raise ValueError("Observation does not match the topic catalog")
        return self


class EvaluatedAttempt(Contract):
    attempt_id: UUID
    exercise_id: UUID
    attempted_at: AwareDatetime
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    evaluation: Evaluation


class MisconceptionRequest(Operation):
    current_attempt: EvaluatedAttempt | None = None
    verified_observations: tuple[VerifiedObservation, ...] = Field(default=(), max_length=100)


class Hypothesis(Contract):
    code: PatternCode
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    confidence: Decimal = Field(ge=0, le=Decimal("0.900"))
    independent_exercises: int = Field(ge=1, le=101)
    confirmed: bool
    recommendation: Literal["worked_example"] | None


class MisconceptionResponse(ProposalResponse):
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    candidate_observations: tuple[VerifiedObservation, ...]
    hypotheses: tuple[Hypothesis, ...]
    event_proposals: tuple[ObservationProposal, ...]
