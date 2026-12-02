"""Internal evaluation service with a separate student-safe view."""

from mentoros_ai.assessment.schemas import AssessmentRecord, Evaluator
from mentoros_ai.contracts.assessment import AssessmentRequest, AssessmentResponse
from mentoros_ai.contracts.learning_events import AttemptProposal


async def evaluate_assessment(request: AssessmentRequest, evaluator: Evaluator) -> AssessmentResponse:
    outcome = await evaluator.evaluate(request.answer, request.reference_expression, request.rules)
    public = AssessmentRecord(
        attempt_id=request.attempt_id, assignment_id=request.assignment_id,
        submission_id=request.submission_id, result=outcome.result, reason=outcome.reason,
    )
    return AssessmentResponse(
        request_id=request.request_id, snapshot_version=request.snapshot_version,
        public_result=public, internal_evaluation=outcome,
        event_proposals=(AttemptProposal(
            student_id=request.student_id, session_id=request.session_id,
            topic_id=request.topic_id, attempt_id=request.attempt_id,
            submission_id=request.submission_id, result=outcome.result,
            idempotency_key=f"attempt_evaluated:{request.attempt_id}",
        ),),
    )
