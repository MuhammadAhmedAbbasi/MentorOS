"""Exactly-once evidence updates and student-scoped learning progress.

The caller owns the transaction. All sessions for a student's topic contend on the
same mastery row, so assessment/session locks alone are not relied on for scoring.
"""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import MentorOSError
from mentoros.domains.assessment.reader import AttemptReader
from mentoros.domains.curriculum.service import CurriculumReader
from mentoros.domains.memory.mastery_policy import POLICY_VERSION, calculate_mastery
from mentoros.domains.memory.mastery_schemas import (
    MasteryAudit,
    MasteryChange,
    ProgressHistory,
    ScoringEvidence,
    TopicProgress,
)
from mentoros.domains.memory.models import MasteryUpdate, StudentTopicMastery


class MasteryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _view(record: MasteryUpdate) -> MasteryAudit:
        evidence = ScoringEvidence.model_validate(record.evidence) if record.evidence else None
        return MasteryAudit(
            update_id=record.id, attempt_id=record.attempt_id, topic_id=record.topic_id,
            previous_score=record.previous_score, new_score=record.new_score,
            applied_delta=record.new_score - record.previous_score,
            attempts_count=evidence.attempts_count_after if evidence else None,
            last_attempt_at=evidence.last_attempt_at_after if evidence else None,
            policy_version=record.policy_version, evidence=evidence,
            sequence=record.sequence, created_at=record.created_at,
        )

    async def for_attempt(self, student_id: UUID, attempt_id: UUID) -> MasteryChange | None:
        record = await self.session.scalar(select(MasteryUpdate).where(
            MasteryUpdate.student_id == student_id, MasteryUpdate.attempt_id == attempt_id,
        ))
        if record is None:
            return None
        return MasteryChange.model_validate(self._view(record).model_dump(include=set(MasteryChange.model_fields)))

    async def apply(self, student_id: UUID, session_id: UUID, attempt_id: UUID) -> MasteryChange:
        evidence = await AttemptReader(self.session).evidence(student_id, session_id, attempt_id)
        existing = await self.for_attempt(student_id, attempt_id)
        if existing is not None:
            return existing
        # Baseline zero is unknown while attempts_count is zero. Even ambiguous
        # attempts get a lockable row, but never establish evidence of low mastery.
        await self.session.execute(insert(StudentTopicMastery).values(
            student_id=student_id, topic_id=evidence.topic_id,
            mastery_score=Decimal("0.000"), attempts_count=0,
        ).on_conflict_do_nothing(index_elements=["student_id", "topic_id"]))
        current = await self.session.scalar(select(StudentTopicMastery).where(
            StudentTopicMastery.student_id == student_id, StudentTopicMastery.topic_id == evidence.topic_id,
        ).with_for_update().execution_options(populate_existing=True))
        if current is None:
            raise MentorOSError("Mastery row could not be initialized")
        # Recheck after acquiring the shared topic lock; another session may have
        # committed this attempt while we waited. The unique attempt FK is a final guard.
        existing = await self.for_attempt(student_id, attempt_id)
        if existing is not None:
            return existing
        calculation = calculate_mastery(
            current.mastery_score, evidence.result, evidence.difficulty, evidence.hints_used,
            evidence.attempted_at, current.last_attempt_at,
        )
        decisive = evidence.result != "ambiguous"
        last_after = current.last_attempt_at
        if decisive:
            last_after = max(current.last_attempt_at, evidence.attempted_at) if current.last_attempt_at else evidence.attempted_at
        snapshot = ScoringEvidence(
            result=evidence.result, difficulty=evidence.difficulty, hints_used=evidence.hints_used,
            attempted_at=evidence.attempted_at, previous_attempt_at=current.last_attempt_at,
            attempts_count_before=current.attempts_count,
            attempts_count_after=current.attempts_count + int(decisive),
            last_attempt_at_after=last_after,
            base_delta=calculation.base_delta, difficulty_weight=calculation.difficulty_weight,
            hint_weight=calculation.hint_weight, recency_weight=calculation.recency_weight,
            raw_delta=calculation.raw_delta,
        )
        audit = MasteryUpdate(
            student_id=student_id, topic_id=evidence.topic_id, attempt_id=attempt_id,
            previous_score=current.mastery_score, new_score=calculation.new_score,
            policy_version=POLICY_VERSION, evidence=snapshot.model_dump(mode="json"),
        )
        self.session.add(audit)
        if decisive:
            current.mastery_score = calculation.new_score
            current.attempts_count = snapshot.attempts_count_after
            current.last_attempt_at = last_after
        await self.session.flush()
        result = await self.for_attempt(student_id, attempt_id)
        if result is None:
            raise MentorOSError("Mastery audit was not persisted")
        return result

    async def progress(self, student_id: UUID, subject_code: str, topic_code: str) -> TopicProgress:
        curriculum = CurriculumReader(self.session)
        topic = await curriculum.topic(await curriculum.subject_id(subject_code), topic_code)
        current = await self.session.scalar(select(StudentTopicMastery).where(
            StudentTopicMastery.student_id == student_id, StudentTopicMastery.topic_id == topic.id,
        ))
        return TopicProgress(
            topic_id=topic.id, topic_code=topic.code,
            mastery_score=current.mastery_score if current and current.attempts_count else None,
            attempts_count=current.attempts_count if current else 0,
            last_attempt_at=current.last_attempt_at if current else None,
        )

    async def history(
        self, student_id: UUID, subject_code: str, topic_code: str, *,
        limit: int = 20, before_sequence: int | None = None,
    ) -> ProgressHistory:
        if not 1 <= limit <= 50 or (before_sequence is not None and before_sequence <= 0):
            raise ValueError("Invalid history page limit or cursor")
        curriculum = CurriculumReader(self.session)
        topic = await curriculum.topic(await curriculum.subject_id(subject_code), topic_code)
        query = select(MasteryUpdate).where(
            MasteryUpdate.student_id == student_id, MasteryUpdate.topic_id == topic.id,
        )
        if before_sequence is not None:
            query = query.where(MasteryUpdate.sequence < before_sequence)
        rows = list(await self.session.scalars(query.order_by(MasteryUpdate.sequence.desc()).limit(limit + 1)))
        entries = tuple(self._view(row) for row in rows[:limit])
        return ProgressHistory(
            topic_id=topic.id, topic_code=topic.code, entries=entries,
            next_before_sequence=entries[-1].sequence if len(rows) > limit else None,
        )
