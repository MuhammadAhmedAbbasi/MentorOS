"""Stateless turns; trusted context can be pushed or loaded through an adapter."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from mentoros_ai.contracts.assessment import AssessmentRequest, AssessmentResponse
from mentoros_ai.contracts.base import Scope, Version
from mentoros_ai.contracts.context import LearningContext
from mentoros_ai.contracts.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)
from mentoros_ai.contracts.learning_events import EventProposal


class TutoringRequest(Scope):
    contract_version: Literal["1"] = "1"
    request_id: UUID
    snapshot_version: Version
    student_message: str = Field(min_length=1, max_length=4000)
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    topic_code: str | None = Field(default=None, min_length=1, max_length=64)
    active_exercise_id: UUID | None = None
    context: LearningContext | None = None
    assessment_input: AssessmentRequest | None = Field(default=None, repr=False)

    @field_validator("student_message")
    @classmethod
    def nonblank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A current message is required")
        return value

    @field_validator("intent", mode="before")
    @classmethod
    def normalize_intent(cls, value: object) -> Intent:
        try:
            return Intent(value) if isinstance(value, str) else Intent.UNKNOWN
        except ValueError:
            return Intent.UNKNOWN

    @model_validator(mode="after")
    def answer_scope(self) -> "TutoringRequest":
        item = self.assessment_input
        if item is not None:
            if self.intent != Intent.ANSWER or item.answer != self.student_message:
                raise ValueError("Assessment input requires the explicit matching answer turn")
            if (item.student_id, item.session_id, item.subject_code, item.topic_code,
                item.exercise_id, item.snapshot_version, item.request_id) != (
                self.student_id, self.session_id, self.subject_code, self.topic_code,
                self.active_exercise_id, self.snapshot_version, self.request_id,
            ):
                raise ValueError("Assessment input does not match the authorized turn")
        return self


class TutoringResponse(Scope):
    contract_version: Literal["1"] = "1"
    request_id: UUID
    snapshot_version: Version
    persistence: Literal["not_committed"] = "not_committed"
    route: Route
    diagnostic_signal: DiagnosticSignal | None
    decision: Decision
    topic_code: str | None
    assessment: AssessmentResponse | None = None
    event_proposals: tuple[EventProposal, ...] = ()


class TeachingContent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal[
        "explanation", "hint", "worked_example", "prerequisite_review",
        "practice", "diagnostic_question",
    ]
    text: str = Field(min_length=8, max_length=4000)
    topic_code: str | None = Field(default=None, min_length=1, max_length=64)
    generation_status: Literal["generated", "fallback", "unavailable"]
    model: str = Field(min_length=1, max_length=128)
    prompt_version: Literal["day9-teaching-v1", "day10-teaching-v1", "day12-authored-v1"] = "day9-teaching-v1"
    fallback_code: Literal[
        "none", "provider_unavailable", "invalid_output", "unsupported_action",
        "missing_context", "active_exercise_context_missing",
        "hint_safety_rejected",
        "authored_safe_content", "generation_disabled",
    ] = "none"

    @field_validator("text")
    @classmethod
    def nonblank_teaching_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Teaching text must not be blank")
        return value

    @model_validator(mode="after")
    def status_consistency(self) -> "TeachingContent":
        if self.generation_status == "generated" and self.fallback_code != "none":
            raise ValueError("Generated content cannot carry a fallback code")
        if self.generation_status != "generated" and self.fallback_code == "none":
            raise ValueError("Fallback content requires an explicit fallback code")
        return self


class TutoringGenerationResponse(TutoringResponse):
    teaching_response: TeachingContent
