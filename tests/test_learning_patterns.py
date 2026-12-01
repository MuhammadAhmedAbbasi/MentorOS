"""Authored evidence detection remains inside the bounded evaluator, without an LLM."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.evaluator import MathEvaluator
from mentoros.domains.assessment.schemas import AnswerRules, ErrorPattern, Evaluation
from mentoros.domains.memory.misconception_policy import confidence_for_support
from mentoros.domains.tutoring.schemas.decisions import DiagnosticSignal, TeachingAction
from mentoros.domains.tutoring.services.strategy import choose_action


@pytest.mark.parametrize("answer, result, codes", [
    ("2/5", "incorrect", ("add_numerators_and_denominators",)),
    ("0.4", "incorrect", ("add_numerators_and_denominators",)),
    ("5/6", "correct", ()), ("17", "incorrect", ()), ("I do not know", "ambiguous", ()),
    ("__import__('os')", "ambiguous", ()),
])
async def test_only_specific_incorrect_signature_suggests_a_hypothesis(answer, result, codes):
    rules = AnswerRules(error_patterns=(ErrorPattern(code="add_numerators_and_denominators", expression="2/5"),))
    outcome = await MathEvaluator().evaluate(answer, "5/6", rules)
    assert outcome.result == result and outcome.misconception_codes == codes
    assert "2/5" not in str(outcome.model_dump()) and "5/6" not in str(outcome.model_dump())


@pytest.mark.parametrize("patterns", [
    (ErrorPattern(code="unsafe", expression="x.__class__"),),
    (ErrorPattern(code="not_wrong", expression="5/6"),),
    (ErrorPattern(code="duplicate_a", expression="2/5"), ErrorPattern(code="duplicate_b", expression="0.4")),
])
async def test_invalid_or_indistinguishable_authored_patterns_are_configuration_errors(patterns):
    with pytest.raises(AssessmentError, match="configuration"):
        await MathEvaluator().evaluate("2/5", "5/6", AnswerRules(error_patterns=patterns))


def test_pattern_configuration_and_observations_are_bounded():
    with pytest.raises(ValidationError):
        AnswerRules(error_patterns=tuple(ErrorPattern(code=f"pattern_{i}", expression="1") for i in range(4)))
    with pytest.raises(ValidationError):
        Evaluation(result="correct", reason="equivalent", misconception_codes=("possible_error",))
    with pytest.raises(ValidationError):
        Evaluation(result="incorrect", reason="not_equivalent", misconception_codes=("same", "same"))
    with pytest.raises(ValidationError):
        AnswerRules(error_patterns=(ErrorPattern(code="same", expression="1"), ErrorPattern(code="same", expression="2")))


@pytest.mark.parametrize("count, confidence", [(1, "0.400"), (2, "0.600"), (3, "0.800"), (4, "0.900"), (20, "0.900")])
def test_confidence_policy_is_transparent_bounded_and_not_certainty(count, confidence):
    assert confidence_for_support(count) == Decimal(confidence)
    with pytest.raises(ValueError):
        confidence_for_support(0)


def test_confirmed_patterns_change_default_teaching_but_preserve_explicit_requests():
    assert choose_action(DiagnosticSignal.LOW, confirmed_misconception=True).action == TeachingAction.WORKED_EXAMPLE
    assert choose_action(DiagnosticSignal.LOW, confirmed_misconception=False).action == TeachingAction.EXPLAIN
    assert choose_action(DiagnosticSignal.UNKNOWN, confirmed_misconception=True).action == TeachingAction.DIAGNOSE
    assert choose_action(DiagnosticSignal.LOW, confirmed_misconception=True, requested_action=TeachingAction.HINT,
                         has_active_exercise=True).action == TeachingAction.HINT
    assert choose_action(DiagnosticSignal.LOW, confirmed_misconception=True,
                         prerequisite_gaps=("arithmetic",)).action == TeachingAction.REVIEW_PREREQUISITE
    assert choose_action(DiagnosticSignal.LOW, confirmed_misconception=True,
                         requested_action=TeachingAction.PRACTICE).action == TeachingAction.PRACTICE
