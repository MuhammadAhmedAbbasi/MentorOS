"""Backend-authorized, student-visible exercise material. No grading configuration."""

from typing import Annotated
from uuid import UUID

from pydantic import Field, field_validator

from mentoros_ai.contracts.base import Code, Contract

HintText = Annotated[str, Field(min_length=8, max_length=300)]


class ExerciseQuestion(Contract):
    exercise_id: UUID
    assignment_id: UUID
    topic_id: UUID
    topic_code: Code
    question_text: str = Field(min_length=1, max_length=1000)
    difficulty: int = Field(ge=1, le=10, strict=True)
    # The backend author must attest these are incremental, solution-free hints.
    # Generation may choose one verbatim; it cannot invent an exercise solution.
    safe_hints: tuple[HintText, ...] = Field(default=(), max_length=3)

    @field_validator("question_text")
    @classmethod
    def nonblank_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank")
        return value
