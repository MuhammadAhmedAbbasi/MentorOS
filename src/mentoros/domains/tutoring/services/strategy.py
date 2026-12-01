"""Transparent Day 4 rules; these select actions without generating teaching content."""

import re

from mentoros.domains.tutoring.schemas.decisions import (
    Decision,
    DiagnosticSignal,
    TeachingAction,
)
from mentoros.domains.tutoring.services.context import MasteryEvidence


def classify_mastery(evidence: MasteryEvidence | None) -> DiagnosticSignal:
    if evidence is None or evidence.attempts_count == 0:
        return DiagnosticSignal.UNKNOWN
    if evidence.score < 0.3:
        return DiagnosticSignal.LOW
    if evidence.score < 0.65:
        return DiagnosticSignal.MEDIUM
    return DiagnosticSignal.HIGH


def choose_action(
    signal: DiagnosticSignal | None,
    *,
    prerequisite_gaps: tuple[str, ...] = (),
    requested_action: TeachingAction | None = None,
    student_message: str = "",
    has_active_exercise: bool = False,
    confirmed_misconception: bool = False,
) -> Decision:
    if signal not in set(DiagnosticSignal):
        return Decision(action=TeachingAction.FALLBACK, reason="invalid_diagnostic_signal")
    # Explicit metadata wins over the small convenience heuristic. No answer detection by regex.
    wants_hint = requested_action == TeachingAction.HINT or (
        requested_action is None and re.search(r"\bhint\b", student_message, re.IGNORECASE) is not None
    )
    if wants_hint:
        if has_active_exercise:
            return Decision(action=TeachingAction.HINT, reason="hint_requested_for_active_exercise")
        return Decision(action=TeachingAction.DIAGNOSE, reason="hint_requires_active_exercise")
    if prerequisite_gaps:
        return Decision(action=TeachingAction.REVIEW_PREREQUISITE, reason="prerequisite_evidence_gap")
    if requested_action in {
        TeachingAction.EXPLAIN, TeachingAction.WORKED_EXAMPLE,
        TeachingAction.PRACTICE, TeachingAction.DIAGNOSE,
    }:
        return Decision(action=requested_action, reason="explicit_student_request")
    if signal == DiagnosticSignal.UNKNOWN:
        return Decision(action=TeachingAction.DIAGNOSE, reason="no_evaluated_evidence")
    if confirmed_misconception:
        return Decision(action=TeachingAction.WORKED_EXAMPLE, reason="repeated_error_pattern_evidence")
    if requested_action == TeachingAction.ADVANCE and signal == DiagnosticSignal.HIGH:
        return Decision(action=TeachingAction.ADVANCE, reason="advance_requested_with_high_mastery")
    if signal in {DiagnosticSignal.LOW, DiagnosticSignal.MEDIUM}:
        return Decision(action=TeachingAction.EXPLAIN, reason="developing_understanding")
    return Decision(action=TeachingAction.PRACTICE, reason="confirm_understanding_with_practice")
