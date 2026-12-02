"""Inspectable next-step rules; no model calls, persistence, or assignment creation."""

from decimal import Decimal
from typing import Literal

from mentoros_ai.assessment.schemas import Evaluation
from mentoros_ai.contracts.adaptive import NextAction
from mentoros_ai.contracts.context import LearningContext, MasteryEvidence
from mentoros_ai.contracts.decisions import Decision, DiagnosticSignal, TeachingAction
from mentoros_ai.contracts.mastery import MasteryResponse
from mentoros_ai.contracts.misconceptions import MisconceptionResponse
from mentoros_ai.teaching.strategy import classify_mastery


def plan_next_action(
    context: LearningContext, decision: Decision, *,
    evaluation: Evaluation | None = None, mastery: MasteryResponse | None = None,
    misconceptions: MisconceptionResponse | None = None,
    requested_action: TeachingAction | None = None,
) -> NextAction:
    basis: Literal["authorized_snapshot", "proposed_learning"] = (
        "proposed_learning" if evaluation is not None else "authorized_snapshot"
    )

    def recommend(action, reason, topic=context.topic_code):
        return NextAction(action=action, reason=reason, topic_code=topic, basis=basis)

    # Ambiguous evidence is neither wrong nor a basis for a mastery change. Keep
    # the same assignment active and ask for supported answer notation.
    if evaluation is not None and evaluation.result == "ambiguous":
        return recommend(TeachingAction.DIAGNOSE, "clarify_ambiguous_answer")
    if decision.status == "unsupported_intent":
        return recommend(TeachingAction.FALLBACK, "unsupported_intent")
    # Preserve the existing explicit hint priority for an active assignment on
    # conversation turns. Decisive answers complete that assignment instead.
    if evaluation is None and decision.action == TeachingAction.HINT:
        return recommend(TeachingAction.HINT, "continue_selected_action")
    gaps = [item.topic_code for item in context.prerequisites
            if item.mastery and item.mastery.attempts_count > 0 and item.mastery.score < 0.4]
    if gaps:
        return recommend(TeachingAction.REVIEW_PREREQUISITE, "prerequisite_evidence_gap", gaps[0])
    if requested_action in {
        TeachingAction.EXPLAIN, TeachingAction.WORKED_EXAMPLE,
        TeachingAction.PRACTICE, TeachingAction.DIAGNOSE,
    }:
        return recommend(requested_action, "explicit_student_request")
    confirmed = (
        any(item.confirmed for item in misconceptions.hypotheses) if misconceptions is not None
        else any(item.evidence_count >= 2 and item.confidence >= Decimal("0.600")
                 for item in context.misconceptions)
    )
    evidence = context.mastery
    if mastery is not None:
        evidence = MasteryEvidence(
            score=float(mastery.calculation.new_score), attempts_count=mastery.attempts_count_after,
            last_attempt_at=mastery.last_attempt_at_after,
        )
    signal = classify_mastery(evidence)
    if evaluation is not None:
        if confirmed:
            return recommend(TeachingAction.WORKED_EXAMPLE, "repeated_error_pattern_evidence")
        if evaluation.result == "incorrect":
            return recommend(TeachingAction.EXPLAIN, "incorrect_needs_explanation")
        if signal == DiagnosticSignal.HIGH:
            return recommend(TeachingAction.ADVANCE, "correct_with_high_mastery")
        return recommend(TeachingAction.PRACTICE, "correct_needs_independent_practice")
    if signal == DiagnosticSignal.UNKNOWN and decision.action == TeachingAction.DIAGNOSE:
        return recommend(TeachingAction.DIAGNOSE, "no_evaluated_evidence")
    # The current decision already embodies the original policy priorities.
    return recommend(decision.action, "continue_selected_action")
