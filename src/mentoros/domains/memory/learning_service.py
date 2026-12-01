"""Atomic misconception evidence and typed append-only learning events.

Call after mastery.apply() while holding its student/topic lock. This preserves
serialization across sessions and does not create another independent transaction.
"""

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import AssessmentError, MentorOSError
from mentoros.domains.assessment.reader import AttemptReader
from mentoros.domains.curriculum.service import CurriculumReader
from mentoros.domains.memory.learning_schemas import (
    AttemptEventPayload,
    LearningEventPage,
    LearningEventRecord,
    MasteryEventPayload,
    ObservationEventPayload,
)
from mentoros.domains.memory.mastery_schemas import MasteryChange
from mentoros.domains.memory.misconception_policy import DETECTOR_VERSION, confidence_for_support
from mentoros.domains.memory.models import (
    LearningEvent,
    MasteryUpdate,
    MisconceptionObservation,
    StudentMisconception,
    StudentTopicMastery,
)
from mentoros.domains.memory.service import SessionService


class LearningMemoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _event(
        self, student_id: UUID, session_id: UUID, event_type: str, key: str,
        payload: AttemptEventPayload | MasteryEventPayload | ObservationEventPayload,
    ) -> None:
        await self.session.execute(insert(LearningEvent).values(
            student_id=student_id, session_id=session_id, event_type=event_type,
            idempotency_key=key, payload=payload.model_dump(mode="json"),
        ).on_conflict_do_nothing(index_elements=["idempotency_key"]))

    async def record(self, student_id: UUID, session_id: UUID, attempt_id: UUID, change: MasteryChange) -> None:
        evidence = await AttemptReader(self.session).patterns(student_id, session_id, attempt_id)
        await SessionService(self.session).owned(student_id, session_id)
        if (change.attempt_id, change.topic_id) != (attempt_id, evidence.topic_id):
            raise MentorOSError("Learning memory does not match the evaluated attempt")
        audit = await self.session.scalar(select(MasteryUpdate).where(
            MasteryUpdate.student_id == student_id, MasteryUpdate.attempt_id == attempt_id,
            MasteryUpdate.topic_id == evidence.topic_id, MasteryUpdate.id == change.update_id,
        ))
        if audit is None:
            raise MentorOSError("Learning memory requires an owned persisted mastery audit")
        if (change.previous_score, change.new_score, change.policy_version) != (
            audit.previous_score, audit.new_score, audit.policy_version,
        ):
            raise MentorOSError("Learning event does not match persisted mastery values")
        # Reacquiring an already-held lock is safe; also makes direct trusted service
        # calls serialize with scoring. No update can use session-only locking.
        lock = await self.session.scalar(select(StudentTopicMastery).where(
            StudentTopicMastery.student_id == student_id, StudentTopicMastery.topic_id == evidence.topic_id,
        ).with_for_update())
        if lock is None:
            raise MentorOSError("Learning memory requires persisted mastery evidence")
        event_key = f"attempt_evaluated:{attempt_id}"
        if await self.session.scalar(select(LearningEvent.id).where(LearningEvent.idempotency_key == event_key)):
            return
        if evidence.misconception_codes:
            if evidence.result != "incorrect" or evidence.detector_version != DETECTOR_VERSION:
                raise AssessmentError("Misconception observations require supported incorrect-answer evidence")
            catalog = await CurriculumReader(self.session).misconception_ids(
                evidence.topic_id, list(evidence.misconception_codes),
            )
            if set(catalog) != set(evidence.misconception_codes):
                raise AssessmentError("Misconception evidence is not in the topic catalog")
            for code in sorted(catalog):
                misconception_id = catalog[code]
                identity = uuid4()
                inserted = await self.session.scalar(insert(MisconceptionObservation).values(
                    id=identity, student_id=student_id, topic_id=evidence.topic_id,
                    misconception_id=misconception_id, attempt_id=attempt_id, exercise_id=evidence.exercise_id,
                    detector_version=DETECTOR_VERSION, observed_at=evidence.attempted_at,
                ).on_conflict_do_nothing().returning(MisconceptionObservation.id))
                if inserted is None:
                    continue
                aggregate = (await self.session.execute(select(
                    func.count(MisconceptionObservation.id), func.min(MisconceptionObservation.observed_at),
                    func.max(MisconceptionObservation.observed_at),
                ).where(
                    MisconceptionObservation.student_id == student_id,
                    MisconceptionObservation.misconception_id == misconception_id,
                ))).one()
                count = int(aggregate[0])
                statement = insert(StudentMisconception).values(
                    student_id=student_id, topic_id=evidence.topic_id, misconception_id=misconception_id,
                    confidence=confidence_for_support(count), evidence_count=count,
                    first_seen_at=aggregate[1], last_seen_at=aggregate[2],
                )
                await self.session.execute(statement.on_conflict_do_update(
                    index_elements=["student_id", "misconception_id"],
                    set_={key: getattr(statement.excluded, key) for key in (
                        "confidence", "evidence_count", "first_seen_at", "last_seen_at",
                    )},
                ))
                await self._event(student_id, session_id, "misconception_observed", f"misconception_observed:{identity}", ObservationEventPayload(
                    attempt_id=attempt_id, topic_id=evidence.topic_id, observation_id=identity,
                    misconception_id=misconception_id, detector_version=DETECTOR_VERSION,
                ))
        await self._event(student_id, session_id, "attempt_evaluated", event_key, AttemptEventPayload(
            attempt_id=attempt_id, topic_id=evidence.topic_id, result=evidence.result,
            mastery_update_id=change.update_id, policy_version=change.policy_version,
        ))
        await self._event(student_id, session_id, "mastery_updated", f"mastery_updated:{attempt_id}", MasteryEventPayload(
            attempt_id=attempt_id, topic_id=evidence.topic_id, mastery_update_id=change.update_id,
            previous_score=change.previous_score, new_score=change.new_score, policy_version=change.policy_version,
        ))

    async def events(self, student_id: UUID, *, limit: int = 20, before_id: int | None = None) -> LearningEventPage:
        if not 1 <= limit <= 50 or (before_id is not None and before_id <= 0):
            raise ValueError("Invalid learning-event page")
        # Unconfirmed hypothesis events are internal and never exposed on this endpoint.
        query = select(LearningEvent).where(
            LearningEvent.student_id == student_id,
            LearningEvent.event_type.in_(["attempt_evaluated", "mastery_updated"]),
        )
        if before_id is not None:
            query = query.where(LearningEvent.id < before_id)
        rows = list(await self.session.scalars(query.order_by(LearningEvent.id.desc()).limit(limit + 1)))
        events = tuple(LearningEventRecord(
            id=row.id, event_type="attempt_evaluated" if row.event_type == "attempt_evaluated" else "mastery_updated", session_id=row.session_id,
            payload=(AttemptEventPayload if row.event_type == "attempt_evaluated" else MasteryEventPayload).model_validate(row.payload),
            created_at=row.created_at,
        ) for row in rows[:limit])
        return LearningEventPage(events=events, next_before_id=events[-1].id if len(rows) > limit else None)
