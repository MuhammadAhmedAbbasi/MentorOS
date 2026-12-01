"""Read confirmed error-pattern evidence; unverified legacy summaries do not qualify."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.domains.curriculum.service import CurriculumReader
from mentoros.domains.memory.learning_schemas import ConfirmedMisconception, MisconceptionMemory
from mentoros.domains.memory.misconception_policy import (
    CONFIRMATION_CONFIDENCE,
    CONFIRMATION_EXERCISES,
)
from mentoros.domains.memory.models import MisconceptionObservation, StudentMisconception


def confirmed_query(student_id: UUID, topic_id: UUID):
    verified = select(func.count(MisconceptionObservation.id)).where(
        MisconceptionObservation.student_id == StudentMisconception.student_id,
        MisconceptionObservation.topic_id == StudentMisconception.topic_id,
        MisconceptionObservation.misconception_id == StudentMisconception.misconception_id,
    ).correlate(StudentMisconception).scalar_subquery()
    return select(StudentMisconception).where(
        StudentMisconception.student_id == student_id, StudentMisconception.topic_id == topic_id,
        StudentMisconception.confidence >= CONFIRMATION_CONFIDENCE,
        StudentMisconception.evidence_count >= CONFIRMATION_EXERCISES,
        verified >= CONFIRMATION_EXERCISES,
        # Deleting an attempt/session may remove support. A stale summary must not
        # overstate confidence; suppress it until new evidence recomputes the aggregate.
        verified == StudentMisconception.evidence_count,
    )


class MisconceptionMemoryReader:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def confirmed(
        self, student_id: UUID, subject_code: str, topic_code: str, *,
        limit: int = 20, after_id: UUID | None = None,
    ) -> MisconceptionMemory:
        if not 1 <= limit <= 50:
            raise ValueError("Misconception page size must be between 1 and 50")
        curriculum = CurriculumReader(self.session)
        topic = await curriculum.topic(await curriculum.subject_id(subject_code), topic_code)
        query = confirmed_query(student_id, topic.id)
        if after_id is not None:
            query = query.where(StudentMisconception.misconception_id > after_id)
        rows = list(await self.session.scalars(query.order_by(StudentMisconception.misconception_id).limit(limit + 1)))
        catalog = await curriculum.misconception_descriptions(topic.id, [row.misconception_id for row in rows[:limit]])
        entries = tuple(ConfirmedMisconception(
            misconception_id=row.misconception_id, code=catalog[row.misconception_id][0],
            description=catalog[row.misconception_id][1], confidence=row.confidence,
            independent_exercises=row.evidence_count,
            first_seen_at=row.first_seen_at, last_seen_at=row.last_seen_at,
        ) for row in rows[:limit])
        return MisconceptionMemory(
            topic_id=topic.id, topic_code=topic.code, confirmed=entries,
            next_after_id=entries[-1].misconception_id if len(rows) > limit else None,
        )
