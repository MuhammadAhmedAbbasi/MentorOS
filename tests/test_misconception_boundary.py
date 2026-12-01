"""Day 8 learning intelligence survives extraction without authoritative persistence."""

from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import (
    DEMO_TIME,
    synthetic_assessment,
    synthetic_context,
    synthetic_turn,
)
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.assessment.schemas import Evaluation
from mentoros_ai.assessment.service import evaluate_assessment
from mentoros_ai.contracts.context import LearningContext, MisconceptionEvidence
from mentoros_ai.contracts.misconceptions import (
    EvaluatedAttempt,
    MisconceptionRequest,
    VerifiedObservation,
)
from mentoros_ai.misconceptions.evidence import analyze_misconceptions

CODE = "add_numerators_and_denominators"


def observation(**overrides):
    context = synthetic_context()
    values = {
        "student_id": context.student_id, "session_id": context.session_id,
        "subject_code": "math", "topic_id": context.topic_id, "topic_code": "fractions",
        "exercise_id": uuid4(), "attempt_id": uuid4(), "code": CODE, "observed_at": DEMO_TIME,
    }
    return VerifiedObservation(**{**values, **overrides})


def analysis_request(observations=(), current=None):
    context = synthetic_context()
    return MisconceptionRequest(
        student_id=context.student_id, session_id=context.session_id,
        subject_code=context.subject_code, topic_id=context.topic_id, topic_code=context.topic_code,
        snapshot_version=context.snapshot_version, request_id=uuid4(),
        verified_observations=observations, current_attempt=current,
    )


@pytest.mark.parametrize("count,confidence,confirmed", [
    (1, "0.400", False), (2, "0.600", True), (3, "0.800", True),
    (4, "0.900", True), (10, "0.900", True),
])
def test_confirm_only_distinct_verified_support(count, confidence, confirmed):
    result = analyze_misconceptions(analysis_request(tuple(observation() for _ in range(count))))
    item, = result.hypotheses
    assert item.confidence == Decimal(confidence)
    assert item.confirmed == confirmed
    assert item.recommendation == ("worked_example" if confirmed else None)
    assert result.persistence == "not_committed"


def test_same_exercise_and_exact_replay_cannot_inflate_support():
    item = observation()
    repeated = observation(exercise_id=item.exercise_id)
    result = analyze_misconceptions(analysis_request((item, item, repeated)))
    assert result.hypotheses[0].independent_exercises == 1
    assert not result.hypotheses[0].confirmed
    current = EvaluatedAttempt(
        attempt_id=item.attempt_id, exercise_id=item.exercise_id, attempted_at=item.observed_at,
        evaluation=Evaluation(result="incorrect", reason="not_equivalent", misconception_codes=(CODE,)),
    )
    replay = analyze_misconceptions(analysis_request((item,), current))
    assert replay.candidate_observations == () and replay.event_proposals == ()


@pytest.mark.parametrize("patch", [
    {"student_id": uuid4()}, {"topic_id": uuid4()},
])
def test_cross_scope_observations_cannot_confirm(patch):
    with pytest.raises(ValueError, match="authorized scope"):
        analyze_misconceptions(analysis_request((observation(), observation(**patch))))


def test_inconsistent_attempt_metadata_cannot_inflate_support():
    item = observation()
    other = observation(attempt_id=item.attempt_id)
    with pytest.raises(ValueError, match="provenance"):
        analyze_misconceptions(analysis_request((item, other)))


@pytest.mark.parametrize("patch", [
    {"code": "invented"}, {"detector_version": "future-version"},
    {"topic_code": "basic_algebra"}, {"result": "correct"},
    {"observed_at": "2026-11-30T12:00:00"},
])
def test_observation_code_version_topic_and_timestamp_validation(patch):
    with pytest.raises(ValidationError):
        observation(**patch)


def test_fabricated_summary_counts_and_scope_are_rejected():
    with pytest.raises(ValidationError):
        MisconceptionEvidence(code=CODE, confidence=0.9, evidence_count=20)
    context = synthetic_context()
    with pytest.raises(ValidationError, match="outside context scope"):
        LearningContext(**{
            **context.model_dump(), "misconceptions": (MisconceptionEvidence(
                code=CODE, observations=(observation(student_id=uuid4()),),
            ),),
        })


def test_correct_evidence_does_not_resolve_or_decay_existing_hypothesis():
    current = EvaluatedAttempt(attempt_id=uuid4(), exercise_id=uuid4(), attempted_at=DEMO_TIME,
                               evaluation=Evaluation(result="correct", reason="equivalent"))
    result = analyze_misconceptions(analysis_request((observation(), observation()), current))
    assert result.hypotheses[0].confirmed and result.hypotheses[0].confidence == Decimal("0.600")
    assert result.candidate_observations == ()


async def test_real_multiturn_detection_accumulates_and_adapts_only_after_confirmation():
    context = synthetic_context()
    other = synthetic_context("student-b", "session-b")
    loader = InMemoryContextLoader([context, other])
    evaluator = MathEvaluator()
    service = TutoringAgentService(loader, evaluator)
    assert (await service.decide(synthetic_turn())).decision.action == "explain"
    confidences = []
    for index in (0, 1):
        request = synthetic_assessment(index)
        evaluated = await evaluate_assessment(request, evaluator)
        assert evaluated.internal_evaluation.misconception_codes == (CODE,)
        memory_request = analysis_request(current=EvaluatedAttempt(
            attempt_id=request.attempt_id, exercise_id=request.exercise_id, attempted_at=DEMO_TIME,
            evaluation=evaluated.internal_evaluation,
        ))
        result = await loader.simulate_observation(memory_request)
        confidences.append(result.hypotheses[0].confidence)
        decision = await service.decide(synthetic_turn())
        assert decision.decision.action == ("explain" if index == 0 else "worked_example")
        assert decision.persistence == "not_committed"
    assert confidences == [Decimal("0.400"), Decimal("0.600")]
    assert (await service.decide(synthetic_turn(other))).decision.action == "explain"
    # A new process/instance has no synthetic observations; continuity is external.
    restarted = TutoringAgentService(InMemoryContextLoader([context]), evaluator)
    assert (await restarted.decide(synthetic_turn())).decision.action == "explain"
    # Repeating an exercise creates no new synthetic evidence.
    replay = await loader.simulate_observation(memory_request)
    assert replay.hypotheses[0].independent_exercises == 2
    assert replay.event_proposals == ()


async def test_explicit_requests_keep_priority_after_confirmation():
    context = synthetic_context().model_copy(update={"misconceptions": (
        MisconceptionEvidence(code=CODE, observations=(observation(), observation())),
    )})
    service = TutoringAgentService(InMemoryContextLoader([context]), MathEvaluator())
    result = await service.decide(synthetic_turn().model_copy(update={"requested_action": "practice"}))
    assert result.decision.action == "practice"


@pytest.mark.parametrize("index", [0, 1, 2, 3])
async def test_every_authored_signature_and_correct_reference(index):
    request = synthetic_assessment(index)
    evaluator = MathEvaluator()
    incorrect = await evaluate_assessment(request, evaluator)
    assert incorrect.internal_evaluation.misconception_codes == (request.rules.error_patterns[0].code,)
    correct = await evaluate_assessment(request.model_copy(update={"answer": request.reference_expression}), evaluator)
    assert correct.internal_evaluation.result == "correct"
    assert correct.internal_evaluation.misconception_codes == ()
    assert request.reference_expression not in correct.model_dump_json()
