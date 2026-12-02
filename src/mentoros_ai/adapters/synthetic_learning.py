"""Explicit synthetic turn simulation. No production endpoint or durable state."""

import hashlib
import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.contracts.adaptive import AdaptiveLearningResult, AdaptiveRequest
from mentoros_ai.contracts.context import (
    ContextRequest,
    LearningContext,
    MasteryEvidence,
    MisconceptionEvidence,
    RecentMessage,
)
from mentoros_ai.contracts.exercises import ExerciseQuestion
from mentoros_ai.core.exceptions import ContextMismatchError


class SyntheticLearningScenario:
    """An opt-in demo harness, not a backend implementation or authentication stub.

    It consumes results only when apply_turn is called explicitly. A fresh instance
    loses state. Java must implement real transactions, replay and lifecycle rules.
    """

    def __init__(self, fixtures: Iterable[LearningContext], *, environment: str = "development"):
        self.loader = InMemoryContextLoader(fixtures, environment=environment)
        self._revisions: dict[tuple, int] = {}
        self._requests: dict[tuple, str] = {}
        self._attempts: dict[tuple, str] = {}

    async def _current(self, request: AdaptiveRequest) -> LearningContext:
        # Consult the explicitly simulated authority even when the original request
        # supplied inline context. Caller snapshots cannot overwrite the harness.
        query = ContextRequest(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, topic_code=request.topic_code,
            active_exercise_id=request.active_exercise_id, snapshot_version=request.snapshot_version,
        )
        context = await self.loader.load(query)
        if request.context is not None and request.context != context:
            raise ContextMismatchError("Synthetic request is not the current simulated snapshot")
        return context

    def _advance(self, context: LearningContext, **updates) -> LearningContext:
        key = (context.student_id, context.session_id, context.subject_code, context.topic_code)
        supplied = re.fullmatch(r"synthetic-adaptive-([0-9]+)", context.snapshot_version)
        previous_revision = int(supplied[1]) if supplied else 0
        revision = max(self._revisions.get(key, 0), previous_revision) + 1
        result = LearningContext.model_validate({
            **context.model_dump(), **updates,
            "snapshot_version": f"synthetic-adaptive-{revision}",
        })
        self._revisions[key] = revision
        self.loader.put(result)
        return result

    def present_exercise(self, context: LearningContext, question: ExerciseQuestion) -> LearningContext:
        """Explicit synthetic assignment, never an LLM practice prompt."""
        stored = self.loader._contexts.get(self.loader._key(context))
        if stored != context or context.active_exercise_id is not None:
            raise ContextMismatchError("Synthetic assignment requires the current idle snapshot")
        return self._advance(context, active_exercise_id=question.exercise_id, active_exercise=question)

    async def apply_turn(
        self, request: AdaptiveRequest, result: AdaptiveLearningResult,
    ) -> LearningContext:
        """Simulate backend consumption only; no automatic or authoritative write."""
        request = AdaptiveRequest.model_validate(request.model_dump())
        result = AdaptiveLearningResult.model_validate(result.model_dump())
        # Synthetic checks protect demo correctness, not a production trust boundary.
        if (result.student_id, result.session_id, result.subject_code, result.topic_code,
            result.request_id, result.snapshot_version) != (
            request.student_id, request.session_id, request.subject_code, request.topic_code,
            request.request_id, request.snapshot_version,
        ):
            raise ContextMismatchError("Synthetic result does not match its source request")
        fingerprint = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
        turn_key = (request.student_id, request.session_id, request.request_id)
        attempt_key = (
            (request.student_id, request.assessment_input.attempt_id)
            if request.assessment_input else None
        )
        prior = self._requests.get(turn_key)
        attempt_prior = self._attempts.get(attempt_key) if attempt_key else None
        if prior or attempt_prior:
            if (prior or attempt_prior) != fingerprint:
                raise ValueError("Conflicting synthetic replay")
            # Replay leaves the current revision/score/ledger untouched.
            key = (request.student_id, request.session_id, request.subject_code, request.topic_code)
            return self.loader._contexts[key]
        current = await self._current(request)
        updates: dict[str, Any] = {}
        if request.assessment_input is not None:
            assessment = result.assessment
            mastery = result.mastery_proposal
            analysis = result.misconception_analysis
            if assessment is None or mastery is None or analysis is None or request.answer_learning is None:
                raise ValueError("Synthetic answer application requires complete proposals")
            if (assessment.public_result.attempt_id, assessment.public_result.assignment_id,
                assessment.public_result.submission_id) != (
                request.assessment_input.attempt_id, request.assessment_input.assignment_id,
                request.assessment_input.submission_id,
            ):
                raise ValueError("Synthetic attempt IDs do not match")
            if mastery.snapshot_version != current.snapshot_version or analysis.snapshot_version != current.snapshot_version:
                raise ContextMismatchError("Synthetic proposals used a stale snapshot")
            previous = Decimal(str(current.mastery.score)) if current.mastery else Decimal(0)
            if mastery.calculation.new_score - mastery.calculation.applied_delta != previous:
                raise ValueError("Synthetic mastery proposal does not match previous score")
            updates["mastery"] = MasteryEvidence(
                score=float(mastery.calculation.new_score), attempts_count=mastery.attempts_count_after,
                last_attempt_at=mastery.last_attempt_at_after,
            )
            combined = tuple(item for group in current.misconceptions for item in group.observations)
            combined += analysis.candidate_observations
            # Same-exercise repeats do not inflate the synthetic ledger either.
            unique = {(item.code, item.exercise_id): item for item in combined}
            updates["misconceptions"] = tuple(MisconceptionEvidence(
                code=code, observations=tuple(item for item in unique.values() if item.code == code),
            ) for code in sorted({item.code for item in unique.values()}))
            if assessment.public_result.result != "ambiguous":
                updates.update(active_exercise=None, active_exercise_id=None)
        elif result.assessment or result.mastery_proposal or result.misconception_analysis:
            raise ValueError("A synthetic conversation cannot apply assessment proposals")
        recent = (*current.recent_messages, RecentMessage(role="student", content=request.student_message[:1000]))
        if result.teaching_response is not None:
            recent += (RecentMessage(role="assistant", content=result.teaching_response.text[:1000]),)
        updates["recent_messages"] = recent[-6:]
        # No await between revision validation and mutation; no distributed transaction
        # is claimed. This per-instance helper is used only by one synthetic runner.
        advanced = self._advance(current, **updates)
        self._requests[turn_key] = fingerprint
        if attempt_key:
            self._attempts[attempt_key] = fingerprint
        return advanced
