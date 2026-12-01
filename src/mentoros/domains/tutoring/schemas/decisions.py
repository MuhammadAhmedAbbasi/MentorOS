"""Bounded decisions; no generated educational claims or assessment results."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Intent(StrEnum):
    QUESTION = "question"
    CLARIFICATION = "clarification"
    ANSWER = "answer"
    UNKNOWN = "unknown"


class DiagnosticSignal(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TeachingAction(StrEnum):
    EXPLAIN = "explain"
    DIAGNOSE = "diagnose"
    PRACTICE = "practice"
    HINT = "hint"
    REVIEW_PREREQUISITE = "review_prerequisite"
    WORKED_EXAMPLE = "worked_example"
    ADVANCE = "advance"
    FALLBACK = "fallback"


class Route(StrEnum):
    CONVERSATION = "conversation"
    ANSWER = "answer"
    UNSUPPORTED = "unsupported"


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    action: TeachingAction
    reason: str
    status: Literal[
        "decision_only", "assessment_unavailable", "missing_active_exercise", "unsupported_intent",
        "evaluated",
    ] = "decision_only"
