"""Development-only synthetic state, scoped to an injected instance and non-durable."""

from collections.abc import Iterable

from mentoros_ai.contracts.context import (
    ContextRequest,
    LearningContext,
    MisconceptionEvidence,
    validate_scope,
)
from mentoros_ai.contracts.misconceptions import MisconceptionRequest, MisconceptionResponse
from mentoros_ai.core.exceptions import SessionNotFoundError
from mentoros_ai.misconceptions.evidence import analyze_misconceptions


class InMemoryContextLoader:
    """No automatic student creation, default context, disk writes or production use."""

    def __init__(self, fixtures: Iterable[LearningContext] = (), *, environment: str = "development"):
        if environment not in {"development", "test"}:
            raise ValueError("Synthetic context is development-only")
        self._contexts: dict[tuple, LearningContext] = {}
        for context in fixtures:
            self.put(context)

    @staticmethod
    def _key(value: LearningContext | ContextRequest) -> tuple:
        return value.student_id, value.session_id, value.subject_code, value.topic_code

    def put(self, context: LearningContext) -> None:
        context = LearningContext.model_validate(context.model_dump())
        self._contexts[self._key(context)] = context

    async def load(self, request: ContextRequest) -> LearningContext:
        context = self._contexts.get(self._key(request))
        if context is None:
            raise SessionNotFoundError("Synthetic context unavailable")
        return validate_scope(context, request)

    async def simulate_observation(self, request: MisconceptionRequest) -> MisconceptionResponse:
        """Explicit demo mutation only. Actual internal API operations remain pure."""
        context = await self.load(ContextRequest(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, topic_code=request.topic_code,
            snapshot_version=request.snapshot_version,
        ))
        if request.topic_id != context.topic_id or request.verified_observations:
            raise ValueError("Demo evidence must come from the injected synthetic ledger")
        existing = tuple(item for group in context.misconceptions for item in group.observations)
        analysis = analyze_misconceptions(request.model_copy(update={"verified_observations": existing}))
        combined = (*existing, *analysis.candidate_observations)
        groups = tuple(MisconceptionEvidence(
            code=code, observations=tuple(item for item in combined if item.code == code),
        ) for code in sorted({item.code for item in combined}))
        self.put(context.model_copy(update={"misconceptions": groups}))
        return analysis
