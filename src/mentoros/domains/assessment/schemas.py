"""Public assessment contracts never include an answer key or normalized reference."""

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AssessmentSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)


class Evaluation(AssessmentSchema):
    result: Literal["correct", "incorrect", "ambiguous"]
    reason: Literal[
        "equivalent", "not_equivalent", "unsupported_input", "timeout",
        "resource_limit", "worker_failure",
    ]
    # Internal catalog suggestions, never a diagnosis and never returned by the answer API.
    misconception_codes: tuple[str, ...] = Field(default=(), max_length=3)

    @model_validator(mode="after")
    def incorrect_evidence_only(self) -> "Evaluation":
        if self.misconception_codes and self.result != "incorrect":
            raise ValueError("Only incorrect evaluated answers can suggest error patterns")
        if len(set(self.misconception_codes)) != len(self.misconception_codes):
            raise ValueError("Duplicate misconception codes are not evidence")
        return self


class ErrorPattern(AssessmentSchema):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    expression: str = Field(min_length=1, max_length=256)


class AnswerRules(AssessmentSchema):
    # No generated code, tolerance expressions, or arbitrary SymPy options.
    answer_variable: Literal["x", "y", "z"] | None = "x"
    error_patterns: tuple[ErrorPattern, ...] = Field(default=(), max_length=3)

    @model_validator(mode="after")
    def unique_pattern_codes(self) -> "AnswerRules":
        if len({item.code for item in self.error_patterns}) != len(self.error_patterns):
            raise ValueError("Duplicate error pattern codes")
        return self


class Evaluator(Protocol):
    async def evaluate(self, answer: str, expected: str, rules: AnswerRules) -> Evaluation: ...


class AssignExercise(AssessmentSchema):
    topic_code: str = Field(min_length=1, max_length=128)
    difficulty: int = Field(default=4, ge=1, le=10)


class AssignedExercise(AssessmentSchema):
    assignment_id: UUID
    exercise_id: UUID
    topic_code: str
    question_text: str
    difficulty: int


class AnswerSubmission(AssessmentSchema):
    assignment_id: UUID
    submission_id: UUID
    answer: str = Field(min_length=1, max_length=256)


class AssessmentRecord(AssessmentSchema):
    # Public fields only: unconfirmed hypotheses never enter API responses or graph state.
    result: Literal["correct", "incorrect", "ambiguous"]
    reason: Literal[
        "equivalent", "not_equivalent", "unsupported_input", "timeout", "resource_limit", "worker_failure",
    ]
    attempt_id: UUID
    assignment_id: UUID
    submission_id: UUID


class AttemptEvidence(AssessmentSchema):
    attempt_id: UUID
    topic_id: UUID
    difficulty: int = Field(ge=1, le=10)
    hints_used: int = Field(ge=0)
    result: Literal["correct", "incorrect", "ambiguous"]
    attempted_at: datetime


class AttemptPatterns(AttemptEvidence):
    exercise_id: UUID
    detector_version: str | None
    misconception_codes: tuple[str, ...] = Field(default=(), max_length=3)
