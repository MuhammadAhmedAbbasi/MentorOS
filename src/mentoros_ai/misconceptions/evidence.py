"""Pure ledger validation, distinct-exercise counting and observation proposals."""

from collections import defaultdict
from typing import cast

from mentoros_ai.contracts.assessment import PATTERN_TOPICS
from mentoros_ai.contracts.learning_events import ObservationProposal
from mentoros_ai.contracts.misconceptions import (
    Hypothesis,
    MisconceptionRequest,
    MisconceptionResponse,
    PatternCode,
    VerifiedObservation,
)
from mentoros_ai.misconceptions.policy import (
    CONFIRMATION_CONFIDENCE,
    CONFIRMATION_EXERCISES,
    confidence_for_support,
)


def validate_ledger(observations: tuple[VerifiedObservation, ...]) -> None:
    attempts: dict = {}
    scopes = set()
    for item in observations:
        scopes.add((item.student_id, item.subject_code, item.topic_id, item.topic_code))
        identity = (item.exercise_id, item.session_id, item.observed_at)
        if item.attempt_id in attempts and attempts[item.attempt_id] != identity:
            raise ValueError("Inconsistent attempt provenance")
        attempts[item.attempt_id] = identity
    if len(scopes) > 1:
        raise ValueError("Mixed observation ownership or topic")


def analyze_misconceptions(request: MisconceptionRequest) -> MisconceptionResponse:
    existing = request.verified_observations
    for item in existing:
        if (item.student_id, item.subject_code, item.topic_id, item.topic_code) != (
            request.student_id, request.subject_code, request.topic_id, request.topic_code,
        ):
            raise ValueError("Observation is outside the authorized scope")
    candidates = []
    current = request.current_attempt
    if current:
        for code in current.evaluation.misconception_codes:
            if (request.subject_code != "math"
                    or PATTERN_TOPICS.get(code) != request.topic_code):
                raise ValueError("Unsupported pattern or topic")
            candidates.append(VerifiedObservation(
                student_id=request.student_id, session_id=request.session_id,
                subject_code="math", topic_id=request.topic_id,
                topic_code=request.topic_code, exercise_id=current.exercise_id,
                attempt_id=current.attempt_id, code=cast(PatternCode, code),
                observed_at=current.attempted_at,
            ))
    combined = (*existing, *candidates)
    validate_ledger(combined)
    if current:
        prior_codes = {item.code for item in existing if item.attempt_id == current.attempt_id}
        if prior_codes and prior_codes != set(current.evaluation.misconception_codes):
            raise ValueError("Conflicting replayed attempt evidence")
    grouped: dict[PatternCode, set] = defaultdict(set)
    for item in combined:
        grouped[item.code].add(item.exercise_id)
    hypotheses = []
    for code, exercises in sorted(grouped.items()):
        confidence = confidence_for_support(len(exercises))
        confirmed = len(exercises) >= CONFIRMATION_EXERCISES and confidence >= CONFIRMATION_CONFIDENCE
        hypotheses.append(Hypothesis(
            code=code, confidence=confidence, independent_exercises=len(exercises),
            confirmed=confirmed, recommendation="worked_example" if confirmed else None,
        ))
    existing_keys = {(item.code, item.exercise_id) for item in existing}
    new = tuple(item for item in candidates if (item.code, item.exercise_id) not in existing_keys)
    events = tuple(ObservationProposal(
        student_id=item.student_id, session_id=item.session_id, topic_id=item.topic_id,
        attempt_id=item.attempt_id, exercise_id=item.exercise_id, code=item.code,
        idempotency_key=f"misconception_observed:{item.student_id}:{item.code}:{item.exercise_id}",
    ) for item in new)
    return MisconceptionResponse(
        request_id=request.request_id, snapshot_version=request.snapshot_version,
        candidate_observations=new, hypotheses=tuple(hypotheses), event_proposals=events,
    )
