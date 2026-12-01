"""Minimal evidence lookup; mastery code never loads student answers or answer keys."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.models import Exercise, ExerciseAttempt
from mentoros.domains.assessment.schemas import AttemptEvidence, AttemptPatterns


class AttemptReader:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def evidence(self, student_id: UUID, session_id: UUID, attempt_id: UUID) -> AttemptEvidence:
        row = (await self.session.execute(select(
            ExerciseAttempt.id.label("attempt_id"), Exercise.topic_id,
            Exercise.difficulty, ExerciseAttempt.hints_used, ExerciseAttempt.result,
            ExerciseAttempt.created_at.label("attempted_at"),
        ).join(Exercise, Exercise.id == ExerciseAttempt.exercise_id).where(
            ExerciseAttempt.student_id == student_id, ExerciseAttempt.session_id == session_id,
            ExerciseAttempt.id == attempt_id,
        ))).mappings().one_or_none()
        if row is None:
            raise AssessmentError("Evaluated attempt not found")
        return AttemptEvidence.model_validate(row)

    async def patterns(self, student_id: UUID, session_id: UUID, attempt_id: UUID) -> AttemptPatterns:
        evidence = await self.evidence(student_id, session_id, attempt_id)
        row = (await self.session.execute(select(
            ExerciseAttempt.exercise_id, ExerciseAttempt.misconception_codes, ExerciseAttempt.detector_version,
        ).where(
            ExerciseAttempt.student_id == student_id, ExerciseAttempt.session_id == session_id,
            ExerciseAttempt.id == attempt_id,
        ))).mappings().one()
        return AttemptPatterns(**evidence.model_dump(), **row)
