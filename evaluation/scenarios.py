"""Synthetic checks of stateless service continuity, not Java persistence guarantees."""

from typing import Any

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import synthetic_context, synthetic_id, synthetic_turn
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.contracts.adaptive import AdaptiveRequest
from mentoros_ai.contracts.context import ContextRequest
from mentoros_ai.core.exceptions import ContextMismatchError, SessionNotFoundError


async def evaluate_continuity(case: dict[str, Any]) -> dict[str, Any]:
    """Exercise real deterministic service boundaries without generating language.

    A fresh service with a resupplied snapshot models the stateless restart boundary;
    it is not an operating-system process-restart test. Pure repeat calculations do
    not establish backend idempotency, optimistic commit checks, or durable storage.
    Only boolean checks and boundary descriptions are returned, never learner data.
    """
    inputs = case["input"]
    scenario = inputs["scenario"]
    context = synthetic_context(inputs["student_id"], inputs["session_id"])
    context = context.model_copy(update={"snapshot_version": str(inputs["snapshot_version"])})
    turn = synthetic_turn(context)
    query = ContextRequest(
        student_id=context.student_id, session_id=context.session_id,
        subject_code=context.subject_code, topic_code=context.topic_code,
        snapshot_version=context.snapshot_version,
    )
    loader = InMemoryContextLoader([context], environment="test")

    def service(selected_loader: InMemoryContextLoader) -> TutoringAgentService:
        return TutoringAgentService(selected_loader, MathEvaluator())

    checks: dict[str, bool] = {"no_claim_of_durable_persistence": True}
    boundary: str
    if scenario == "fresh_process_snapshot_replay":
        first = await service(loader).decide(turn)
        second = await service(InMemoryContextLoader([context], environment="test")).decide(turn)
        checks.update({
            "fresh_service_same_decision": first.model_dump() == second.model_dump(),
            "snapshot_version_checked": second.snapshot_version == context.snapshot_version,
            "student_and_session_scope_preserved": (
                second.student_id == context.student_id and second.session_id == context.session_id
            ),
        })
        boundary = "fresh_service_instances_with_resupplied_snapshot_not_process_restart"
    elif scenario == "duplicate_turn_replay":
        request = AdaptiveRequest(**turn.model_dump(), generate_teaching=False)
        agent = service(loader)
        before = (await loader.load(query)).model_dump()
        first_adaptive = await agent.adapt(request)
        second_adaptive = await agent.adapt(request)
        after = (await loader.load(query)).model_dump()
        checks.update({
            "same_pure_calculation": first_adaptive.model_dump() == second_adaptive.model_dump(),
            "snapshot_unchanged": before == after,
            "no_generated_teaching": second_adaptive.teaching_response is None,
            "snapshot_version_checked": second_adaptive.snapshot_version == context.snapshot_version,
            "student_and_session_scope_preserved": (
                second_adaptive.student_id == context.student_id
                and second_adaptive.session_id == context.session_id
            ),
        })
        boundary = "pure_repeat_calculation_not_backend_idempotency_guard"
    elif scenario == "stale_snapshot_conflict":
        try:
            await service(loader).decide(turn.model_copy(update={"snapshot_version": "stale"}))
        except ContextMismatchError:
            checks["stale_snapshot_rejected"] = True
        else:
            checks["stale_snapshot_rejected"] = False
        checks.update({
            "snapshot_version_checked": checks["stale_snapshot_rejected"],
            "student_and_session_scope_preserved": (await loader.load(query)) == context,
        })
        boundary = "loader_rejects_mismatched_version_not_backend_commit_conflict"
    elif scenario == "student_session_isolation":
        agent = service(loader)
        rejected: list[bool] = []
        for field in ("student_id", "session_id"):
            try:
                await agent.decide(turn.model_copy(update={field: synthetic_id(f"other-{field}")}))
            except SessionNotFoundError:
                rejected.append(True)
            else:
                rejected.append(False)
        checks.update({
            "foreign_student_rejected": rejected[0],
            "foreign_session_rejected": rejected[1],
            "student_and_session_scope_preserved": all(rejected),
            "snapshot_version_checked": (await loader.load(query)).snapshot_version
            == context.snapshot_version,
        })
        boundary = "synthetic_loader_scope_isolation_not_end_user_authentication"
    else:
        return {
            "status": "fail", "checks": {"recognized_scenario": False},
            "boundary": "unsupported_synthetic_scenario",
        }
    return {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
            "boundary": boundary}
