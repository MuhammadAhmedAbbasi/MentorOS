"""Student-scoped educational evidence snapshots; no write paths."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.domains.memory.models import StudentMisconception, StudentTopicMastery


@dataclass(frozen=True)
class MasterySnapshot:
    score: float
    attempts_count: int


@dataclass(frozen=True)
class MisconceptionSnapshot:
    misconception_id: UUID
    confidence: float
    evidence_count: int


class EvidenceReader:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def mastery(self, student_id: UUID, topic_ids: list[UUID]) -> dict[UUID, MasterySnapshot]:
        rows = await self.session.scalars(select(StudentTopicMastery).where(
            StudentTopicMastery.student_id == student_id,
            StudentTopicMastery.topic_id.in_(topic_ids),
        ))
        return {
            row.topic_id: MasterySnapshot(float(row.mastery_score), row.attempts_count)
            for row in rows
        }

    async def misconceptions(self, student_id: UUID, topic_id: UUID) -> tuple[MisconceptionSnapshot, ...]:
        rows = await self.session.scalars(select(StudentMisconception).where(
            StudentMisconception.student_id == student_id,
            StudentMisconception.topic_id == topic_id,
        ).order_by(
            StudentMisconception.last_seen_at.desc(), StudentMisconception.id,
        ).limit(3))
        return tuple(MisconceptionSnapshot(
            row.misconception_id, float(row.confidence), row.evidence_count,
        ) for row in rows)
