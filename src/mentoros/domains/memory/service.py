"""Session ownership and ordered message persistence. The caller owns the transaction."""

from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import SessionClosedError, SessionNotFoundError
from mentoros.domains.curriculum.service import CurriculumReader, subject_code_for_id
from mentoros.domains.memory.models import CheckpointThread, Message, TutoringSession
from mentoros.domains.memory.schemas import MessageInput, MessageRecord, SessionRecord
from mentoros.domains.students.service import ensure_student


def thread_id(student_id: UUID, session_id: UUID) -> str:
    return f"{student_id}:{session_id}"


class SessionService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, student_id: UUID, subject_code: str) -> SessionRecord:
        subject_id = await CurriculumReader(self.session).subject_id(subject_code)
        await ensure_student(self.session, student_id)
        record = TutoringSession(student_id=student_id, subject_id=subject_id)
        self.session.add(record)
        await self.session.flush()
        self.session.add(CheckpointThread(
            thread_id=thread_id(student_id, record.id), student_id=student_id, session_id=record.id,
        ))
        await self.session.flush()
        return self._record(record, subject_code)

    async def owned(
        self, student_id: UUID, session_id: UUID, *, lock: bool = False,
    ) -> TutoringSession:
        query = select(TutoringSession).where(
            TutoringSession.id == session_id, TutoringSession.student_id == student_id,
        ).execution_options(populate_existing=True)
        if lock:
            query = query.with_for_update()
        record = await self.session.scalar(query)
        if record is None:
            # Same response for a missing session and one owned by someone else.
            raise SessionNotFoundError("Session not found")
        return record

    async def resume(self, student_id: UUID, session_id: UUID) -> SessionRecord:
        record = await self.owned(student_id, session_id)
        code = await subject_code_for_id(self.session, record.subject_id)
        return self._record(record, code)

    @staticmethod
    def _record(record: TutoringSession, subject_code: str) -> SessionRecord:
        return SessionRecord(
            id=record.id, student_id=record.student_id, subject_code=subject_code,
            started_at=record.started_at, ended_at=record.ended_at,
        )

    async def recent_messages(
        self, student_id: UUID, session_id: UUID, *, limit: int = 6,
    ) -> tuple[MessageRecord, ...]:
        if not 1 <= limit <= 6:
            raise ValueError("Recent message limit must be between 1 and 6")
        await self.owned(student_id, session_id)
        records = list(await self.session.scalars(
            select(Message).where(Message.student_id == student_id, Message.session_id == session_id)
            .order_by(Message.sequence.desc()).limit(limit)
        ))
        return tuple(MessageRecord.model_validate(row) for row in reversed(records))

    async def append_message(
        self, student_id: UUID, session_id: UUID, *,
        role: Literal["student", "assistant"], content: str,
    ) -> MessageRecord:
        if role not in {"student", "assistant"}:
            raise ValueError("Unsupported message role")
        validated = MessageInput(content=content)
        owner = await self.owned(student_id, session_id, lock=True)
        if owner.ended_at is not None:
            raise SessionClosedError("Session is closed")
        record = Message(
            student_id=student_id, session_id=session_id, role=role, content=validated.content,
        )
        self.session.add(record)
        await self.session.flush()
        return MessageRecord.model_validate(record)
