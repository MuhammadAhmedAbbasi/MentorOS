"""Catalog provisioning stays in the curriculum domain and does not touch student memory."""

from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.domains.curriculum.models import Misconception


async def ensure_misconception(session: AsyncSession, topic_id: UUID, code: str, description: str) -> None:
    identity = uuid5(NAMESPACE_URL, f"https://mentoros.local/misconceptions/{topic_id}/{code}")
    await session.execute(insert(Misconception).values(
        id=identity, topic_id=topic_id, code=code, description=description,
    ).on_conflict_do_nothing(index_elements=["topic_id", "code"]))
