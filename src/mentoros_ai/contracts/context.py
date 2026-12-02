"""Read-only context boundary; every turn uses a bounded authorized snapshot."""

from decimal import Decimal
from typing import Literal, Protocol
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from mentoros_ai.contracts.base import Code, Contract, Count, Scope, Version
from mentoros_ai.contracts.exercises import ExerciseQuestion
from mentoros_ai.contracts.misconceptions import PatternCode, VerifiedObservation
from mentoros_ai.core.exceptions import ContextMismatchError
from mentoros_ai.misconceptions.policy import confidence_for_support

ContextModel = Contract


class MasteryEvidence(Contract):
    score: float = Field(ge=0, le=1, allow_inf_nan=False)
    attempts_count: Count
    last_attempt_at: AwareDatetime | None = None


class PrerequisiteContext(Contract):
    topic_code: Code
    mastery: MasteryEvidence | None = None


class MisconceptionEvidence(Contract):
    code: PatternCode
    observations: tuple[VerifiedObservation, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def consistent_ledger(self) -> "MisconceptionEvidence":
        from mentoros_ai.misconceptions.evidence import validate_ledger

        validate_ledger(self.observations)
        if any(item.code != self.code for item in self.observations):
            raise ValueError("Observation code does not match summary")
        return self

    @property
    def evidence_count(self) -> int:
        return len({item.exercise_id for item in self.observations})

    @property
    def confidence(self) -> Decimal:
        return confidence_for_support(self.evidence_count)


class RecentMessage(Contract):
    role: Literal["student", "assistant"]
    content: str = Field(min_length=1, max_length=1000)


class ContextRequest(Scope):
    topic_code: Code | None = None
    active_exercise_id: UUID | None = None
    snapshot_version: Version | None = None


class LearningContext(Scope):
    snapshot_version: Version
    topic_code: Code | None = None
    topic_id: UUID | None = None
    active_exercise_id: UUID | None = None
    mastery: MasteryEvidence | None = None
    active_exercise: ExerciseQuestion | None = None
    prerequisites: tuple[PrerequisiteContext, ...] = Field(default=(), max_length=20)
    misconceptions: tuple[MisconceptionEvidence, ...] = Field(default=(), max_length=3)
    recent_messages: tuple[RecentMessage, ...] = Field(default=(), max_length=6)

    @model_validator(mode="after")
    def scoped_evidence(self) -> "LearningContext":
        if self.active_exercise is not None and (
            self.active_exercise.exercise_id, self.active_exercise.topic_id,
            self.active_exercise.topic_code,
        ) != (self.active_exercise_id, self.topic_id, self.topic_code):
            raise ValueError("Active question is outside the context exercise/topic scope")
        if (self.mastery is not None or self.prerequisites or self.misconceptions
                or self.active_exercise_id is not None) and not self.topic_code:
            raise ValueError("Topic evidence requires a resolved topic_code")
        if len({item.code for item in self.misconceptions}) != len(self.misconceptions):
            raise ValueError("Duplicate misconception summary")
        for entry in self.misconceptions:
            for item in entry.observations:
                if (item.student_id, item.subject_code, item.topic_id, item.topic_code) != (
                    self.student_id, self.subject_code, self.topic_id, self.topic_code,
                ):
                    raise ValueError("Misconception evidence is outside context scope")
        return self


def validate_scope(context: LearningContext, request: ContextRequest) -> LearningContext:
    context = LearningContext.model_validate(context.model_dump())
    if (
        (context.student_id, context.session_id, context.subject_code)
        != (request.student_id, request.session_id, request.subject_code)
        or (request.topic_code is not None and context.topic_code != request.topic_code)
        or context.active_exercise_id != request.active_exercise_id
        or (request.snapshot_version is not None
            and context.snapshot_version != request.snapshot_version)
    ):
        raise ContextMismatchError("Context loader returned mismatched tutoring context")
    return context


class ContextLoader(Protocol):
    async def load(self, request: ContextRequest) -> LearningContext:
        """Return authorized context or raise. Identity parameters are not authorization."""
        ...
