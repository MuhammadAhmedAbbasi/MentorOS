"""Answer keys are transient trusted inputs and never part of a response."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from mentoros_ai.assessment.authored_patterns import PATTERN_EXERCISES
from mentoros_ai.assessment.schemas import AnswerRules, AssessmentRecord, Evaluation
from mentoros_ai.contracts.base import Operation, ProposalResponse
from mentoros_ai.contracts.learning_events import AttemptProposal

PATTERN_TOPICS = {item.misconception_code: item.topic_code for item in PATTERN_EXERCISES}


class AssessmentRequest(Operation):
    exercise_id: UUID
    assignment_id: UUID
    attempt_id: UUID
    submission_id: UUID
    answer: str = Field(min_length=1, max_length=256)
    reference_expression: str = Field(min_length=1, max_length=256, repr=False)
    rules: AnswerRules = Field(default_factory=AnswerRules, repr=False)

    @model_validator(mode="after")
    def catalog_scope(self) -> "AssessmentRequest":
        for pattern in self.rules.error_patterns:
            if (self.subject_code != "math"
                    or PATTERN_TOPICS.get(pattern.code) != self.topic_code):
                raise ValueError("Pattern is not in the supported subject/topic catalog")
        return self


class AssessmentResponse(ProposalResponse):
    evaluator_version: Literal["restricted-sympy-v1"] = "restricted-sympy-v1"
    detector_version: Literal["authored-match-v1"] = "authored-match-v1"
    public_result: AssessmentRecord
    internal_evaluation: Evaluation
    event_proposals: tuple[AttemptProposal, ...]
