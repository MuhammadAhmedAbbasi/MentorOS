"""Development identity provisioning; never a production authentication mechanism."""

from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.domains.students.models import Student


async def ensure_student(session: AsyncSession, student_id: UUID) -> None:
    await session.execute(insert(Student).values(id=student_id).on_conflict_do_nothing())
