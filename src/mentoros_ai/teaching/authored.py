"""Bounded authored fraction scaffolds, separate from unverified LLM prose.

The catalog is intentionally small. Its equation references have deterministic
regression checks; this does not establish human educational approval or readiness.
No student text, private grading material, or generated language enters this module.
"""

from typing import Literal

from mentoros_ai.agent.state import TutoringState
from mentoros_ai.contracts.decisions import TeachingAction
from mentoros_ai.contracts.tutoring import TeachingContent
from mentoros_ai.teaching.hints import approved_hints

AUTHORED_VERSION: Literal["day12-authored-v1"] = "day12-authored-v1"
AUTHORED_MODEL = "authored-fractions-v1"
TeachingKind = Literal[
    "explanation", "hint", "worked_example", "prerequisite_review", "practice",
    "diagnostic_question",
]
FallbackCode = Literal[
    "authored_safe_content", "unsupported_action", "missing_context",
    "active_exercise_context_missing", "hint_safety_rejected",
]
_KINDS: dict[TeachingAction, TeachingKind] = {
    TeachingAction.EXPLAIN: "explanation",
    TeachingAction.HINT: "hint",
    TeachingAction.WORKED_EXAMPLE: "worked_example",
    TeachingAction.REVIEW_PREREQUISITE: "prerequisite_review",
    TeachingAction.PRACTICE: "practice",
    TeachingAction.DIAGNOSE: "diagnostic_question",
}

FRACTION_EXPLANATION = (
    "Use fractions of the same-sized whole. A half, a quarter, and a sixth are "
    "different amounts. Rewriting a fraction changes the number and size of its "
    "pieces without changing the amount. Multiply its numerator and denominator "
    "by the same positive whole number.\n"
    "1/2 = 6/12\n"
    "1/4 = 3/12\n"
    "1/6 = 2/12\n"
    "For addition, choose a common denominator, add the numerators, and keep "
    "the common denominator. Can you explain why the pieces must be equal-sized?"
)
FRACTION_WORKED_EXAMPLE = (
    "Separate ungraded example: add one quarter and one sixth of the same-sized "
    "whole. The denominators differ, so use twelfths. Multiply numerator and "
    "denominator of one quarter by three, and of one sixth by two.\n"
    "1/4 = 3/12\n"
    "1/6 = 2/12\n"
    "3/12 + 2/12 = 5/12\n"
    "The total is five twelfths, which is less than a half: a half is six twelfths. "
    "Try explaining why the denominator remains twelve."
)
_ACTIVE_CONCEPT = (
    "For your exercise, first check that the fractions describe the same-sized "
    "whole. Rewrite them as equal-sized parts without changing their amounts. "
    "Then combine the numerators while keeping the common denominator. "
    "Ask for an approved incremental hint if you need a next step."
)
_ARITHMETIC_REVIEW = (
    "Let's review arithmetic before fraction addition. Addition combines counts "
    "of the same kind of item: two counters and three counters make five counters.\n"
    "2 + 3 = 5\n"
    "For fractions, a common denominator names that same kind of equal-sized part. "
    "Before returning to fractions, how many counters are four counters and one "
    "more counter?"
)


def _response(
    text: str, topic: str | None, kind: TeachingKind, *, code: FallbackCode = "authored_safe_content",
    unavailable: bool = False,
) -> TeachingContent:
    return TeachingContent(
        kind=kind, text=text, topic_code=topic,
        generation_status="unavailable" if unavailable else "fallback",
        model=AUTHORED_MODEL, prompt_version=AUTHORED_VERSION, fallback_code=code,
    )


def authored_content(state: TutoringState) -> TeachingContent:
    """Return only known authored content for the already-selected action."""
    context, decision = state.context, state.decision
    action = decision.action if decision else TeachingAction.FALLBACK
    kind = _KINDS.get(action, "explanation")
    topic = context.topic_code if context else None
    if not context or not topic:
        return _response(
            "I need the authorized current learning topic before offering authored support.",
            topic, kind, code="missing_context", unavailable=True,
        )
    if topic != "fractions" or action not in _KINDS:
        return _response(
            "Authored support is not available for this topic and teaching action yet.",
            topic, kind, code="unsupported_action", unavailable=True,
        )
    if action == TeachingAction.HINT:
        question = context.active_exercise
        if state.active_exercise_id is None or question is None:
            return _response(
                "Please share the authorized exercise question before I offer an incremental hint.",
                topic, kind, code="active_exercise_context_missing",
            )
        hints = approved_hints(question)
        if not hints:
            return _response(
                "There is no approved safe hint for this exercise. Please ask your teacher for help.",
                topic, kind, code="hint_safety_rejected",
            )
        return _response(hints[0], topic, kind)
    if action == TeachingAction.REVIEW_PREREQUISITE:
        arithmetic_gap = "arithmetic" in state.prerequisite_gaps or any(
            item.topic_code == "arithmetic" and item.mastery is not None
            and item.mastery.attempts_count > 0 and item.mastery.score < .4
            for item in context.prerequisites
        )
        if not arithmetic_gap:
            return _response(
                "I need a supported authorized arithmetic prerequisite gap before offering this review.",
                topic, kind, code="missing_context", unavailable=True,
            )
        return _response(_ARITHMETIC_REVIEW, topic, kind)
    if action == TeachingAction.DIAGNOSE:
        return _response(
            "How would you begin adding a quarter and a sixth of the same-sized whole? "
            "Tell me what the denominators mean and which step you would try first.",
            topic, kind,
        )
    if action == TeachingAction.PRACTICE:
        return _response(
            "Ungraded practice, not an assigned or automatically graded exercise: "
            "add a quarter and a half of the same-sized whole. First rewrite them "
            "using a common denominator, then describe why your pieces have equal size.",
            topic, kind,
        )
    if state.active_exercise_id is not None:
        # Avoid solving an active assignment by accidentally reusing its operands.
        return _response(_ACTIVE_CONCEPT, topic, kind)
    if action == TeachingAction.WORKED_EXAMPLE:
        return _response(FRACTION_WORKED_EXAMPLE, topic, kind)
    return _response(FRACTION_EXPLANATION, topic, kind)
