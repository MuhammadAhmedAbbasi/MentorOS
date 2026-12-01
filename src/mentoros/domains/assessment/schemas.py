"""Public assessment contracts never include an answer key or normalized reference."""

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssessmentSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)


class Evaluation(AssessmentSchema):
    result: Literal["correct", "incorrect", "ambiguous"]
    reason: Literal[
        "equivalent", "not_equivalent", "unsupported_input", "timeout",
        "resource_limit", "worker_failure",
    ]


class AnswerRules(AssessmentSchema):
    # No generated code, tolerance expressions, or arbitrary SymPy options.
    answer_variable: Literal["x", "y", "z"] | None = "x"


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


class AssessmentRecord(Evaluation):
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
