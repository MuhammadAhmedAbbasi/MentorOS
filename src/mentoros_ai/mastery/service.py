"""Wrap the unchanged heuristic-v1 calculation; never update authoritative state."""

from dataclasses import asdict

from mentoros_ai.contracts.learning_events import MasteryProposal
from mentoros_ai.contracts.mastery import CalculationDetails, MasteryRequest, MasteryResponse
from mentoros_ai.mastery.policy import calculate_mastery


def propose_mastery(request: MasteryRequest) -> MasteryResponse:
    calculation = calculate_mastery(
        request.previous_score, request.result, request.difficulty, request.hints_used,
        request.attempted_at, request.previous_attempt_at,
    )
    decisive = request.result != "ambiguous"
    last_after = request.previous_attempt_at
    if decisive:
        last_after = max(request.attempted_at, last_after) if last_after else request.attempted_at
    return MasteryResponse(
        request_id=request.request_id, snapshot_version=request.snapshot_version,
        calculation=CalculationDetails(**asdict(calculation)),
        attempts_count_after=request.attempts_count + int(decisive),
        last_attempt_at_after=last_after,
        event_proposals=(MasteryProposal(
            student_id=request.student_id, session_id=request.session_id, topic_id=request.topic_id,
            attempt_id=request.attempt_id, previous_score=request.previous_score,
            new_score=calculation.new_score, idempotency_key=f"mastery_updated:{request.attempt_id}",
        ),),
    )
