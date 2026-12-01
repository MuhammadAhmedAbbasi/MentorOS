"""PostgreSQL ContextLoader composed from domain services, extending the Day 4 contract."""

from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import AssessmentError, SessionNotFoundError
from mentoros.domains.assessment.service import AssignmentService
from mentoros.domains.curriculum.service import CurriculumReader
from mentoros.domains.memory.reader import EvidenceReader, MasterySnapshot
from mentoros.domains.memory.service import SessionService
from mentoros.domains.tutoring.services.context import (
    ContextRequest,
    LearningContext,
    MasteryEvidence,
    MisconceptionEvidence,
    PrerequisiteContext,
    RecentMessage,
)


def _evidence(value: MasterySnapshot | None) -> MasteryEvidence | None:
    if value is None:
        return None
    return MasteryEvidence(score=value.score, attempts_count=value.attempts_count)


class PostgresContextLoader:
    def __init__(self, session: AsyncSession):
        self.sessions = SessionService(session)
        self.curriculum = CurriculumReader(session)
        self.evidence = EvidenceReader(session)

    async def load(self, request: ContextRequest) -> LearningContext:
        owner = await self.sessions.owned(request.student_id, request.session_id)
        subject_id = await self.curriculum.subject_id(request.subject_code)
        if owner.subject_id != subject_id:
            raise SessionNotFoundError("Session not found in this subject")
        if request.active_exercise_id is not None:
            topic = await AssignmentService(self.sessions.session).validate_active(
                request.student_id, request.session_id, subject_id, request.active_exercise_id,
            )
            if request.topic_code is not None and request.topic_code != topic.code:
                raise AssessmentError("Exercise assignment does not match the requested topic")
            request = request.model_copy(update={"topic_code": topic.code})
        recent = await self.sessions.recent_messages(request.student_id, request.session_id)
        context = LearningContext(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code,
            recent_messages=tuple(RecentMessage(role=row.role, content=row.content[:1000]) for row in recent),
        )
        if request.topic_code is None:
            return context
        topic = await self.curriculum.topic(subject_id, request.topic_code)
        prerequisites = await self.curriculum.prerequisites(subject_id, topic.id)
        mastery = await self.evidence.mastery(
            request.student_id, [topic.id, *(item.id for item in prerequisites)],
        )
        misconceptions = await self.evidence.misconceptions(request.student_id, topic.id)
        codes = await self.curriculum.misconception_codes(
            topic.id, [item.misconception_id for item in misconceptions],
        )
        return context.model_copy(update={
            "topic_code": topic.code, "topic_id": topic.id,
            "mastery": _evidence(mastery.get(topic.id)),
            "prerequisites": tuple(PrerequisiteContext(
                topic_code=item.code, mastery=_evidence(mastery.get(item.id)),
            ) for item in prerequisites),
            "misconceptions": tuple(MisconceptionEvidence(
                code=codes[item.misconception_id], confidence=item.confidence,
                evidence_count=item.evidence_count,
            ) for item in misconceptions if item.misconception_id in codes),
        })
