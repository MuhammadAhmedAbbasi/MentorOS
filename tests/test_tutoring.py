"""Day 4 behavior is fully executable without PostgreSQL or Ollama."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from mentoros_ai.agent.graph import build_tutoring_graph
from mentoros_ai.agent.nodes import diagnose_state, load_context, select_action
from mentoros_ai.agent.routing import route_intent
from mentoros_ai.agent.state import TutoringState
from mentoros_ai.contracts.context import (
    ContextLoader,
    LearningContext,
    MasteryEvidence,
    PrerequisiteContext,
)
from mentoros_ai.contracts.decisions import (
    Decision,
    DiagnosticSignal,
    Intent,
    Route,
    TeachingAction,
)
from mentoros_ai.core.exceptions import MentorOSError, SessionNotFoundError
from mentoros_ai.teaching.strategy import choose_action, classify_mastery


@pytest.fixture
def state():
    return TutoringState(
        student_id=uuid4(), session_id=uuid4(), subject_code="physics",
        student_message="Help with functions", current_topic_code="functions",
    )


@pytest.fixture
def context(state):
    return LearningContext(
        snapshot_version="test-v1",
        student_id=state.student_id, session_id=state.session_id,
        subject_code=state.subject_code, topic_code=state.current_topic_code,
    )


@pytest.fixture
def loader(context):
    service = AsyncMock(spec=ContextLoader)
    service.load.return_value = context
    return service


def test_state_defaults_and_private_fields(state):
    assert state.intent == Intent.QUESTION
    assert state.context is None
    assert state.decision is None
    assert state.prerequisite_gaps == ()
    with pytest.raises(ValidationError, match="Extra inputs"):
        TutoringState.model_validate({**state.model_dump(), "expected_answer": "private"})


@pytest.mark.parametrize("score", [-0.1, 1.1, float("nan"), float("inf")])
def test_invalid_evidence_rejected(score):
    with pytest.raises(ValidationError):
        MasteryEvidence(score=score, attempts_count=1)


@pytest.mark.parametrize("intent, expected", [
    ("question", Route.CONVERSATION), ("clarification", Route.CONVERSATION),
    ("answer", Route.ANSWER), ("unexpected", Route.UNSUPPORTED),
    (None, Route.UNSUPPORTED),
])
def test_explicit_routing(state, intent, expected):
    parsed = TutoringState.model_validate({**state.model_dump(), "intent": intent})
    assert route_intent(parsed) == expected


def test_number_with_active_exercise_still_requires_explicit_answer_intent(state):
    numeric = state.model_copy(update={"student_message": "42", "active_exercise_id": uuid4()})
    assert route_intent(numeric) == Route.CONVERSATION


@pytest.mark.parametrize("score, attempts, signal", [
    (0, 0, DiagnosticSignal.UNKNOWN), (0.9, 0, DiagnosticSignal.UNKNOWN),
    (0, 1, DiagnosticSignal.LOW), (0.299, 1, DiagnosticSignal.LOW),
    (0.3, 1, DiagnosticSignal.MEDIUM), (0.649, 1, DiagnosticSignal.MEDIUM),
    (0.65, 1, DiagnosticSignal.HIGH), (1, 8, DiagnosticSignal.HIGH),
])
def test_mastery_boundaries(score, attempts, signal):
    assert classify_mastery(MasteryEvidence(score=score, attempts_count=attempts)) == signal


def test_absent_evidence_is_unknown():
    assert classify_mastery(None) == DiagnosticSignal.UNKNOWN


def test_prerequisite_gaps_require_evidence(state, context):
    prerequisites = (
        PrerequisiteContext(topic_code="unknown"),
        PrerequisiteContext(topic_code="no_attempts", mastery=MasteryEvidence(score=0, attempts_count=0)),
        PrerequisiteContext(topic_code="weak", mastery=MasteryEvidence(score=0.399, attempts_count=2)),
        PrerequisiteContext(topic_code="boundary", mastery=MasteryEvidence(score=0.4, attempts_count=1)),
    )
    context = context.model_copy(update={"prerequisites": prerequisites})
    update = diagnose_state(state.model_copy(update={"context": context}))
    assert update["diagnostic_signal"] == DiagnosticSignal.UNKNOWN
    assert update["prerequisite_gaps"] == ("weak",)


def test_diagnosis_requires_loaded_context(state):
    with pytest.raises(MentorOSError, match="not been loaded"):
        diagnose_state(state)


@pytest.mark.parametrize("signal, expected", [
    (DiagnosticSignal.UNKNOWN, TeachingAction.DIAGNOSE),
    (DiagnosticSignal.LOW, TeachingAction.EXPLAIN),
    (DiagnosticSignal.MEDIUM, TeachingAction.EXPLAIN),
    (DiagnosticSignal.HIGH, TeachingAction.PRACTICE),
    ("invalid", TeachingAction.FALLBACK), (None, TeachingAction.FALLBACK),
])
def test_default_actions(signal, expected):
    assert choose_action(signal).action == expected


@pytest.mark.parametrize("signal", list(DiagnosticSignal))
def test_hint_precedes_mastery_and_prerequisite_rules(signal):
    decision = choose_action(
        signal, requested_action=TeachingAction.HINT,
        has_active_exercise=True, prerequisite_gaps=("fractions",),
    )
    assert decision.action == TeachingAction.HINT


def test_text_hint_and_no_active_exercise():
    assert choose_action(
        DiagnosticSignal.LOW, student_message="A HINT please", has_active_exercise=True
    ).action == TeachingAction.HINT
    assert choose_action(
        DiagnosticSignal.HIGH, requested_action=TeachingAction.HINT
    ).reason == "hint_requires_active_exercise"


def test_explicit_request_overrides_hint_keyword():
    assert choose_action(
        DiagnosticSignal.LOW, requested_action=TeachingAction.EXPLAIN,
        student_message="Explain why that hint works", has_active_exercise=True,
    ).action == TeachingAction.EXPLAIN


@pytest.mark.parametrize("action", [
    TeachingAction.EXPLAIN, TeachingAction.WORKED_EXAMPLE,
    TeachingAction.PRACTICE, TeachingAction.DIAGNOSE,
])
def test_explicit_learning_requests(action):
    assert choose_action(DiagnosticSignal.UNKNOWN, requested_action=action).action == action


def test_prerequisite_review_and_advancement():
    assert choose_action(
        DiagnosticSignal.HIGH, prerequisite_gaps=("arithmetic",)
    ).action == TeachingAction.REVIEW_PREREQUISITE
    assert choose_action(
        DiagnosticSignal.HIGH, requested_action=TeachingAction.ADVANCE
    ).action == TeachingAction.ADVANCE
    assert choose_action(
        DiagnosticSignal.UNKNOWN, requested_action=TeachingAction.ADVANCE
    ).action == TeachingAction.DIAGNOSE


async def test_loading_partial_update_preserves_input_and_resets_old_outputs(state, loader):
    stale = state.model_copy(update={
        "decision": Decision(action=TeachingAction.HINT, reason="prior_turn"),
        "diagnostic_signal": DiagnosticSignal.HIGH, "prerequisite_gaps": ("old",),
    })
    update = await load_context(stale, loader)
    result = stale.model_copy(update=update)
    assert result.student_message == state.student_message
    assert result.student_id == state.student_id
    assert result.decision is None and result.diagnostic_signal is None
    assert result.prerequisite_gaps == ()
    request = loader.load.call_args.args[0]
    assert request.student_id == state.student_id and request.session_id == state.session_id
    assert request.subject_code == "physics"


@pytest.mark.parametrize("field, value", [
    ("student_id", uuid4()), ("session_id", uuid4()),
    ("subject_code", "other"), ("topic_code", "wrong"),
])
async def test_context_mismatch_fails_closed(state, context, loader, field, value):
    loader.load.return_value = context.model_copy(update={field: value})
    with pytest.raises(MentorOSError, match="mismatched"):
        await build_tutoring_graph(loader).ainvoke(state.model_dump())


async def test_loader_errors_propagate_without_fabricated_context(state, loader):
    loader.load.side_effect = SessionNotFoundError("Session unavailable")
    with pytest.raises(SessionNotFoundError):
        await build_tutoring_graph(loader).ainvoke(state.model_dump())


@pytest.mark.parametrize("intent, exercise, expected_nodes, status", [
    ("question", False, ["load_context", "diagnose_state", "select_action"], "decision_only"),
    ("clarification", False, ["load_context", "diagnose_state", "select_action"], "decision_only"),
    ("answer", True, ["load_context", "assessment_unavailable"], "assessment_unavailable"),
    ("answer", False, ["load_context", "assessment_unavailable"], "missing_active_exercise"),
    ("unexpected", False, ["load_context", "unsupported_intent"], "unsupported_intent"),
])
async def test_compiled_graph_paths_terminate_without_io(
    state, loader, monkeypatch, intent, exercise, expected_nodes, status,
):
    # Fail immediately on accidental infrastructure use. Only the loader mock is permitted.
    def forbidden(*args, **kwargs):
        pytest.fail("Deterministic graph touched database or LLM infrastructure")

    monkeypatch.setattr("mentoros_ai.llm.provider.get_chat_model", forbidden)
    monkeypatch.setattr("langchain_core.language_models.chat_models.BaseChatModel.ainvoke", forbidden)
    initial = {**state.model_dump(), "intent": intent}
    if exercise:
        initial["active_exercise_id"] = uuid4()
        loader.load.return_value = loader.load.return_value.model_copy(
            update={"active_exercise_id": initial["active_exercise_id"]})
    graph = build_tutoring_graph(loader)
    updates = [update async for update in graph.astream(initial, stream_mode="updates")]
    assert [next(iter(update)) for update in updates] == expected_nodes
    result = dict(initial)
    for update in updates:
        for patch in update.values():
            result.update(patch)
    final = TutoringState.model_validate(result)
    assert final.decision.status == status
    assert final.student_message == state.student_message
    assert final.context.mastery is None
    assert "evaluation_result" not in result and "mastery_updated" not in result
    loader.load.assert_awaited_once()


async def test_graph_state_can_be_reused_without_stale_diagnosis(state, loader, context):
    graph = build_tutoring_graph(loader)
    initial = await graph.ainvoke(state.model_dump())
    assert initial["diagnostic_signal"] == DiagnosticSignal.UNKNOWN
    exercise = uuid4()
    loader.load.return_value = context.model_copy(update={"active_exercise_id": exercise})
    final = await graph.ainvoke({**initial, "intent": "answer", "active_exercise_id": exercise})
    assert final["diagnostic_signal"] is None
    assert final["decision"].status == "assessment_unavailable"


def test_select_action_missing_signal_is_safe(state):
    assert select_action(state)["decision"].action == TeachingAction.FALLBACK


async def test_graph_answer_handler_follows_evaluation_path_and_terminates(state, loader):
    from mentoros_ai.assessment.schemas import AssessmentRecord

    expected = AssessmentRecord(
        attempt_id=uuid4(), assignment_id=uuid4(), submission_id=uuid4(),
        result="correct", reason="equivalent",
    )
    handler = AsyncMock(return_value=expected)
    graph = build_tutoring_graph(loader, answer_handler=handler)
    initial = state.model_copy(update={"intent": Intent.ANSWER, "active_exercise_id": uuid4()})
    loader.load.return_value = loader.load.return_value.model_copy(
        update={"active_exercise_id": initial.active_exercise_id})
    updates = [patch async for patch in graph.astream(initial.model_dump(), stream_mode="updates")]
    assert [next(iter(patch)) for patch in updates] == ["load_context", "evaluate_answer"]
    evaluated = updates[-1]["evaluate_answer"]
    assert evaluated["assessment"] == expected
    assert evaluated["decision"].status == "evaluated"
    assert evaluated["active_exercise_id"] is None
    handler.assert_awaited_once()


async def test_graph_proposes_learning_only_after_evaluation(state, loader):
    from mentoros_ai.assessment.schemas import AssessmentRecord

    assessment = AssessmentRecord(
        attempt_id=uuid4(), assignment_id=uuid4(), submission_id=uuid4(),
        result="correct", reason="equivalent",
    )
    from mentoros_ai.contracts.learning_events import AttemptProposal

    proposals = (AttemptProposal(
        student_id=state.student_id, session_id=state.session_id, topic_id=uuid4(),
        attempt_id=assessment.attempt_id, submission_id=assessment.submission_id,
        result="correct", idempotency_key=f"attempt_evaluated:{assessment.attempt_id}",
    ),)
    evaluate = AsyncMock(return_value=assessment)
    update = AsyncMock(return_value=proposals)
    graph = build_tutoring_graph(loader, answer_handler=evaluate, memory_handler=update)
    initial = state.model_copy(update={"intent": Intent.ANSWER, "active_exercise_id": uuid4()})
    loader.load.return_value = loader.load.return_value.model_copy(
        update={"active_exercise_id": initial.active_exercise_id})
    patches = [patch async for patch in graph.astream(initial.model_dump(), stream_mode="updates")]
    assert [next(iter(patch)) for patch in patches] == ["load_context", "evaluate_answer", "update_memory"]
    assert update.call_args.args[0].assessment == assessment
    assert patches[-1]["update_memory"] == {"event_proposals": proposals}
    evaluate.assert_awaited_once()
    update.assert_awaited_once()
