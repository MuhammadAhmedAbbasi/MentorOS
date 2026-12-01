"""Small deterministic nodes returning partial updates so unrelated state survives."""

from typing import TypedDict
from uuid import UUID

from mentoros.core.exceptions import MentorOSError
from mentoros.domains.assessment.schemas import AssessmentRecord
from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.schemas.decisions import (
    Decision,
    DiagnosticSignal,
    Route,
    TeachingAction,
)
from mentoros.domains.tutoring.services.context import (
    ContextLoader,
    ContextRequest,
    LearningContext,
)
from mentoros.domains.tutoring.services.strategy import choose_action, classify_mastery


class StateUpdate(TypedDict, total=False):
    context: LearningContext
    route: Route | None
    diagnostic_signal: DiagnosticSignal | None
    prerequisite_gaps: tuple[str, ...]
    decision: Decision | None
    assessment: AssessmentRecord | None
    mastery_update_id: UUID | None
    active_exercise_id: UUID | None


async def load_context(state: TutoringState, loader: ContextLoader) -> StateUpdate:
    if state.student_message is None or not state.student_message.strip():
        raise MentorOSError("Current tutoring message is required")
    request = ContextRequest(
        student_id=state.student_id, session_id=state.session_id,
        subject_code=state.subject_code, topic_code=state.current_topic_code,
        active_exercise_id=state.active_exercise_id,
    )
    context = await loader.load(request)
    if (
        context.student_id != request.student_id
        or context.session_id != request.session_id
        or context.subject_code != request.subject_code
        or (request.topic_code is not None and context.topic_code != request.topic_code)
    ):
        # Do not include private context, IDs, or messages in an error payload.
        raise MentorOSError("Context loader returned mismatched tutoring context")
    # Reset per-turn outputs, including when callers reuse a prior graph result.
    return {
        "context": context, "route": None, "diagnostic_signal": None,
        "prerequisite_gaps": (), "decision": None, "assessment": None, "mastery_update_id": None,
    }


def diagnose_state(state: TutoringState) -> StateUpdate:
    context = state.context
    if context is None:
        raise MentorOSError("Tutoring context has not been loaded")
    gaps = tuple(
        item.topic_code for item in context.prerequisites
        if item.mastery is not None
        and item.mastery.attempts_count > 0 and item.mastery.score < 0.4
    )
    return {
        "route": Route.CONVERSATION,
        "diagnostic_signal": classify_mastery(context.mastery), "prerequisite_gaps": gaps,
    }


def select_action(state: TutoringState) -> StateUpdate:
    return {"decision": choose_action(
        state.diagnostic_signal,
        prerequisite_gaps=state.prerequisite_gaps,
        requested_action=state.requested_action, student_message=state.student_message or "",
        has_active_exercise=state.active_exercise_id is not None,
        confirmed_misconception=any(
            item.evidence_count >= 2 and item.confidence >= 0.6 for item in state.context.misconceptions
        ) if state.context else False,
    )}


def assessment_unavailable(state: TutoringState) -> StateUpdate:
    return {
        "route": Route.ANSWER,
        "decision": Decision(
            action=TeachingAction.FALLBACK,
            reason="assessment_is_not_implemented" if state.active_exercise_id else "no_active_exercise",
            status="assessment_unavailable" if state.active_exercise_id else "missing_active_exercise",
        ),
    }


def unsupported_intent(state: TutoringState) -> StateUpdate:
    return {
        "route": Route.UNSUPPORTED,
        "decision": Decision(
            action=TeachingAction.FALLBACK, reason="unknown_intent", status="unsupported_intent"
        ),
    }
