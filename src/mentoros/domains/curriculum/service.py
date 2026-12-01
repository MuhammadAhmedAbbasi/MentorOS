"""Read-only curriculum lookups without leaking ORM records across domain boundaries."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import TopicNotFoundError
from mentoros.domains.curriculum.models import Misconception, Subject, Topic, TopicPrerequisite


@dataclass(frozen=True)
class TopicReference:
    id: UUID
    code: str


async def subject_code_for_id(session: AsyncSession, subject_id: UUID) -> str:
    code = await session.scalar(select(Subject.code).where(Subject.id == subject_id))
    if code is None:
        raise TopicNotFoundError("Subject not found")
    return code


class CurriculumReader:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def subject_id(self, code: str) -> UUID:
        identity = await self.session.scalar(select(Subject.id).where(Subject.code == code))
        if identity is None:
            raise TopicNotFoundError("Subject not found")
        return identity

    async def topic(self, subject_id: UUID, code: str) -> TopicReference:
        record = await self.session.scalar(select(Topic).where(
            Topic.subject_id == subject_id, Topic.code == code,
        ))
        if record is None:
            raise TopicNotFoundError("Topic not found in this subject")
        return TopicReference(record.id, record.code)

    async def topic_by_id(self, subject_id: UUID, topic_id: UUID) -> TopicReference:
        record = await self.session.scalar(select(Topic).where(
            Topic.subject_id == subject_id, Topic.id == topic_id,
        ))
        if record is None:
            raise TopicNotFoundError("Topic not found in this subject")
        return TopicReference(record.id, record.code)

    async def prerequisites(self, subject_id: UUID, topic_id: UUID) -> tuple[TopicReference, ...]:
        rows = await self.session.scalars(
            select(Topic).join(TopicPrerequisite, TopicPrerequisite.prerequisite_id == Topic.id)
            .where(TopicPrerequisite.topic_id == topic_id, Topic.subject_id == subject_id)
            .order_by(Topic.code)
        )
        return tuple(TopicReference(row.id, row.code) for row in rows)

    async def misconception_codes(self, topic_id: UUID, ids: list[UUID]) -> dict[UUID, str]:
        rows = await self.session.execute(select(Misconception.id, Misconception.code).where(
            Misconception.topic_id == topic_id, Misconception.id.in_(ids),
        ))
        return dict(rows.all())

    async def misconception_ids(self, topic_id: UUID, codes: list[str]) -> dict[str, UUID]:
        rows = await self.session.execute(select(Misconception.code, Misconception.id).where(
            Misconception.topic_id == topic_id, Misconception.code.in_(codes),
        ))
        return dict(rows.all())

    async def misconception_descriptions(self, topic_id: UUID, ids: list[UUID]) -> dict[UUID, tuple[str, str]]:
        rows = await self.session.execute(select(Misconception.id, Misconception.code, Misconception.description).where(
            Misconception.topic_id == topic_id, Misconception.id.in_(ids),
        ))
        return {identity: (code, description) for identity, code, description in rows}
