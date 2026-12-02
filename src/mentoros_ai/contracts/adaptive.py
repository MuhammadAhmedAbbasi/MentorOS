"""Unified operation over authorized snapshots; never a committed learning record."""

from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from mentoros_ai.contracts.base import Code, Contract, Count
from mentoros_ai.contracts.decisions import Intent, TeachingAction
from mentoros_ai.contracts.mastery import MasteryResponse
from mentoros_ai.contracts.misconceptions import MisconceptionResponse
from mentoros_ai.contracts.tutoring import TeachingContent, TutoringRequest, TutoringResponse


class AnswerLearningInput(Contract):
    attempted_at: AwareDatetime
    hints_used: Count = 0


class AdaptiveRequest(TutoringRequest):
    # The reference and rules stay in inherited assessment_input, outside graph state.
    answer_learning: AnswerLearningInput | None = None
    generate_teaching: bool = Field(default=True, strict=True)

    @model_validator(mode="after")
    def complete_answer(self) -> "AdaptiveRequest":
        if self.intent == Intent.ANSWER:
            if self.assessment_input is None or self.answer_learning is None:
                raise ValueError("Adaptive answers require trusted assessment and learning metadata")
        elif self.answer_learning is not None:
            raise ValueError("Answer metadata is only valid for explicit answer intent")
        return self


class NextAction(Contract):
    action: TeachingAction
    reason: Literal[
        "clarify_ambiguous_answer", "prerequisite_evidence_gap", "explicit_student_request",
        "repeated_error_pattern_evidence", "incorrect_needs_explanation",
        "correct_with_high_mastery", "correct_needs_independent_practice",
        "no_evaluated_evidence", "continue_selected_action", "unsupported_intent",
    ]
    topic_code: Code | None
    basis: Literal["authorized_snapshot", "proposed_learning"]
    assignment_status: Literal["recommendation_only"] = "recommendation_only"
    planner_version: Literal["adaptive-rules-v1"] = "adaptive-rules-v1"


class AdaptiveLearningResult(TutoringResponse):
    # Reuse the existing route/decision/assessment/event envelope, with no copies
    # of context, input text or reference expressions in the result.
    teaching_response: TeachingContent | None = None
    mastery_proposal: MasteryResponse | None = None
    misconception_analysis: MisconceptionResponse | None = None
    next_action: NextAction
