"""Bounded teaching generation over the existing chat-model provider abstraction."""

import re
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel

from mentoros_ai.agent.state import TutoringState
from mentoros_ai.contracts.decisions import TeachingAction
from mentoros_ai.contracts.tutoring import TeachingContent
from mentoros_ai.core.config import Settings, get_settings, reject_content_tracing
from mentoros_ai.core.exceptions import LLMInvocationError
from mentoros_ai.llm.base import invoke_chat_model
from mentoros_ai.teaching.authored import authored_content
from mentoros_ai.teaching.hints import approved_hints
from mentoros_ai.teaching.prompts.builder import PROMPT_VERSION, build_messages

MAX_OUTPUT_CHARS = 4000
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TeachingKind = Literal[
    "explanation", "hint", "worked_example", "prerequisite_review", "practice", "diagnostic_question",
]
GenerationStatus = Literal["generated", "fallback", "unavailable"]
FallbackCode = Literal[
    "none", "provider_unavailable", "invalid_output", "unsupported_action", "missing_context",
    "active_exercise_context_missing",
    "hint_safety_rejected",
    "generation_disabled",
]
_KINDS: dict[TeachingAction, TeachingKind] = {
    TeachingAction.EXPLAIN: "explanation",
    TeachingAction.HINT: "hint",
    TeachingAction.WORKED_EXAMPLE: "worked_example",
    TeachingAction.REVIEW_PREREQUISITE: "prerequisite_review",
    TeachingAction.PRACTICE: "practice",
    TeachingAction.DIAGNOSE: "diagnostic_question",
}


def teaching_kind(action: TeachingAction | None) -> TeachingKind:
    return _KINDS.get(action, "explanation") if action is not None else "explanation"


class TeachingGenerator:
    def __init__(
        self, model: BaseChatModel, *, settings: Settings | None = None,
        model_name: str | None = None,
    ):
        self.model = model
        self.settings = Settings.model_validate((settings or get_settings()).model_dump())
        self.model_name = model_name or self.settings.llm_model

    async def generate(self, state: TutoringState) -> TeachingContent:
        reject_content_tracing()
        if self.settings.teaching_mode == "authored":
            return authored_content(state)
        if self.settings.teaching_mode == "disabled":
            return fallback_content(
                "generation_disabled", state.context.topic_code if state.context else None,
                "disabled", teaching_kind(state.decision.action if state.decision else None),
                unavailable=True,
            )
        decision = state.decision
        context = state.context
        topic = context.topic_code if context else None
        action = decision.action if decision else TeachingAction.FALLBACK
        if action not in _KINDS:
            return _fallback("unavailable", "unsupported_action", topic, self.model_name)
        kind = _KINDS[action]
        if not context or not topic:
            return _fallback("unavailable", "missing_context", topic, self.model_name, kind)
        hints: tuple[str, ...] = ()
        if action == TeachingAction.HINT and state.active_exercise_id is not None:
            question = context.active_exercise
            if question is None:
                return _fallback(
                    "fallback", "active_exercise_context_missing", topic, self.model_name, "hint",
                )
            hints = approved_hints(question)
            if not hints:
                return _fallback("fallback", "hint_safety_rejected", topic, self.model_name, "hint")
        try:
            messages = build_messages(state)
        except ValueError:
            return _fallback("unavailable", "missing_context", topic, self.model_name, kind)
        try:
            answer = await invoke_chat_model(self.model, list(messages), settings=self.settings)
        except LLMInvocationError:
            return _fallback("fallback", "provider_unavailable", topic, self.model_name, kind)
        content = getattr(answer, "content", None)
        if not isinstance(content, str):
            return _fallback("fallback", "invalid_output", topic, self.model_name, kind)
        text = _CONTROL.sub("", content).strip()
        if len(text) < 8 or len(text) > MAX_OUTPUT_CHARS or "\ufffd" in text:
            return _fallback("fallback", "invalid_output", topic, self.model_name, kind)
        if hints and text not in hints:
            return _fallback("fallback", "hint_safety_rejected", topic, self.model_name, "hint")
        if action == TeachingAction.PRACTICE and not re.search(r"\b(ungraded|not graded)\b", text, re.IGNORECASE):
            text = f"Ungraded practice (not an assigned or graded exercise): {text}"
        if len(text) > MAX_OUTPUT_CHARS:
            return _fallback("fallback", "invalid_output", topic, self.model_name, kind)
        return TeachingContent(
            kind=kind, text=text, topic_code=topic, generation_status="generated",
            model=self.model_name, prompt_version=PROMPT_VERSION,
        )

    def unavailable(self, state: TutoringState) -> TeachingContent:
        topic = state.context.topic_code if state.context else None
        action = state.decision.action if state.decision else TeachingAction.FALLBACK
        kind = teaching_kind(action)
        return fallback_content("provider_unavailable", topic, self.model_name, kind)


def _fallback(
    status: GenerationStatus, code: FallbackCode, topic: str | None, model: str,
    kind: TeachingKind = "explanation",
) -> TeachingContent:
    text_by_code = {
        "provider_unavailable": "I can't prepare a teaching response right now. Please try again shortly.",
        "invalid_output": "I couldn't prepare a clear response just now. Please try again.",
        "unsupported_action": "I need a supported tutoring action before I can prepare a response.",
        "missing_context": "I need the current learning topic before I can prepare a personalized response.",
        "active_exercise_context_missing": (
            "Please share the exercise question so I can give a hint without revealing its solution."
        ),
        "hint_safety_rejected": (
            "I can't provide a safe incremental hint for this exercise yet. Please ask your teacher for a hint."
        ),
        "generation_disabled": "Teaching text is disabled for this service. Deterministic decisions remain available.",
    }
    return TeachingContent(
        kind=kind, text=text_by_code[code], topic_code=topic,
        generation_status=status, model=model, prompt_version=PROMPT_VERSION,
        fallback_code=code,
    )


def fallback_content(
    code: FallbackCode, topic: str | None, model: str, kind: TeachingKind = "explanation",
    *, unavailable: bool = False,
) -> TeachingContent:
    return _fallback("unavailable" if unavailable else "fallback", code, topic, model, kind)
