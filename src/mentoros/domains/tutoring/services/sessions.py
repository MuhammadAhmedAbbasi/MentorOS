"""Atomic conversation and assessment turns around the bounded tutoring graph."""

from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from mentoros.core.exceptions import AssessmentError, MentorOSError, SessionClosedError
from mentoros.core.logging import session_id_var
from mentoros.domains.assessment.evaluator import MathEvaluator
from mentoros.domains.assessment.schemas import (
    AnswerSubmission,
    AssessmentRecord,
    AssignedExercise,
    AssignExercise,
    Evaluator,
)
from mentoros.domains.assessment.service import AssignmentService
from mentoros.domains.memory.learning_schemas import LearningEventPage, MisconceptionMemory
from mentoros.domains.memory.learning_service import LearningMemoryService
from mentoros.domains.memory.mastery_schemas import ProgressHistory, TopicProgress
from mentoros.domains.memory.mastery_service import MasteryService
from mentoros.domains.memory.misconception_service import MisconceptionMemoryReader
from mentoros.domains.memory.schemas import SessionRecord
from mentoros.domains.memory.service import SessionService, thread_id
from mentoros.domains.tutoring.graph.graph import build_tutoring_graph
from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.schemas.decisions import Intent
from mentoros.domains.tutoring.schemas.sessions import (
    AnswerResult,
    SessionView,
    TurnResult,
    TutoringTurn,
)
from mentoros.domains.tutoring.services.postgres_context import PostgresContextLoader
from mentoros.infrastructure.database.checkpoints import transactional_saver


class TutoringSessions:
    """One database transaction per operation; never accepts user checkpoint configuration."""

    def __init__(self, engine: AsyncEngine, *, evaluator: Evaluator | None = None):
        self.engine = engine
        self.evaluator = evaluator if evaluator is not None else MathEvaluator()

    @staticmethod
    def _config(student_id: UUID, session_id: UUID) -> RunnableConfig:
        return {"configurable": {"thread_id": thread_id(student_id, session_id)}}

    async def create(self, student_id: UUID, subject_code: str) -> SessionRecord:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await SessionService(session).create(student_id, subject_code)

    async def progress(self, student_id: UUID, subject_code: str, topic_code: str) -> TopicProgress:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await MasteryService(session).progress(student_id, subject_code, topic_code)

    async def progress_history(
        self, student_id: UUID, subject_code: str, topic_code: str, *,
        limit: int = 20, before_sequence: int | None = None,
    ) -> ProgressHistory:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await MasteryService(session).history(
                student_id, subject_code, topic_code, limit=limit, before_sequence=before_sequence,
            )

    async def misconceptions(
        self, student_id: UUID, subject_code: str, topic_code: str, *,
        limit: int = 20, after_id: UUID | None = None,
    ) -> MisconceptionMemory:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await MisconceptionMemoryReader(session).confirmed(
                student_id, subject_code, topic_code, limit=limit, after_id=after_id,
            )

    async def learning_events(self, student_id: UUID, *, limit: int = 20, before_id: int | None = None) -> LearningEventPage:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await LearningMemoryService(session).events(student_id, limit=limit, before_id=before_id)

    async def resume(self, student_id: UUID, session_id: UUID) -> SessionView:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            memory = SessionService(session)
            await memory.owned(student_id, session_id, lock=True)
            record = await memory.resume(student_id, session_id)
            recent = await memory.recent_messages(student_id, session_id)
            saver = await transactional_saver(connection)
            saved = await saver.aget_tuple(self._config(student_id, session_id))
            prior = None
            if saved:
                prior = TutoringState.model_validate(saved.checkpoint["channel_values"])
                self._check_identity(prior, student_id, session_id, record.subject_code)
            active = await AssignmentService(session).active(student_id, session_id)
            owner = await memory.owned(student_id, session_id)
            active_topic = await AssignmentService(session).topic(active, owner.subject_id) if active else None
            return SessionView(
                session=record, recent_messages=recent,
                current_topic_code=active_topic.code if active_topic else prior.current_topic_code if prior else None,
                active_exercise_id=active.exercise_id if active else None,
                active_assignment_id=active.id if active else None,
            )

    @staticmethod
    def _check_identity(
        state: TutoringState, student_id: UUID, session_id: UUID, subject_code: str,
    ) -> None:
        if (state.student_id, state.session_id, state.subject_code) != (
            student_id, session_id, subject_code,
        ):
            raise MentorOSError("Checkpoint identity does not match session")

    async def turn(self, student_id: UUID, session_id: UUID, turn: TutoringTurn) -> TurnResult:
        token = session_id_var.set(str(session_id))
        try:
            async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
                memory = SessionService(session)
                owner = await memory.owned(student_id, session_id, lock=True)
                if owner.ended_at is not None:
                    raise SessionClosedError("Session is closed")
                if turn.intent == Intent.ANSWER:
                    raise AssessmentError("Submit exercise answers through the answer endpoint with a submission ID")
                record = await memory.resume(student_id, session_id)
                saver = await transactional_saver(connection)
                config = self._config(student_id, session_id)
                saved = await saver.aget_tuple(config)
                previous = None
                if saved:
                    previous = TutoringState.model_validate(saved.checkpoint["channel_values"])
                    self._check_identity(previous, student_id, session_id, record.subject_code)
                active = await AssignmentService(session).active(student_id, session_id)
                active_topic = await AssignmentService(session).topic(active, owner.subject_id) if active else None
                topic_code = (
                    turn.topic_code if "topic_code" in turn.model_fields_set
                    else active_topic.code if active_topic else previous.current_topic_code if previous else None
                )
                # Only continuity fields carry over. Every new message replaces intent,
                # requests, context and decisions, so old turn metadata cannot leak forward.
                state = TutoringState(
                    student_id=student_id, session_id=session_id, subject_code=record.subject_code,
                    student_message=turn.content, intent=turn.intent,
                    requested_action=turn.requested_action,
                    current_topic_code=topic_code,
                    active_exercise_id=(
                        active.exercise_id if active and active_topic and topic_code == active_topic.code else None
                    ),
                )
                graph = build_tutoring_graph(PostgresContextLoader(session), checkpointer=saver)
                result = TutoringState.model_validate(await graph.ainvoke(
                    state.model_dump(), config=config, durability="sync",
                ))
                # Do not fabricate an assistant response for a planning-only graph.
                message = await memory.append_message(
                    student_id, session_id, role="student", content=turn.content,
                )
                if result.decision is None or result.route is None:
                    raise MentorOSError("Tutoring graph returned no decision")
                return TurnResult(
                    session_id=session_id, message=message,
                    current_topic_code=result.context.topic_code if result.context else None,
                    route=result.route, diagnostic_signal=result.diagnostic_signal,
                    decision=result.decision,
                )
        finally:
            session_id_var.reset(token)

    async def assign(
        self, student_id: UUID, session_id: UUID, request: AssignExercise,
    ) -> AssignedExercise:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            memory = SessionService(session)
            owner = await memory.owned(student_id, session_id, lock=True)
            if owner.ended_at is not None:
                raise SessionClosedError("Session is closed")
            record, created = await AssignmentService(session).assign(
                student_id, session_id, owner.subject_id, request.topic_code, request.difficulty,
            )
            if created:
                await memory.append_message(
                    student_id, session_id, role="assistant", content=record.question_text,
                )
            return record

    async def answer(
        self, student_id: UUID, session_id: UUID, submission: AnswerSubmission,
    ) -> AnswerResult:
        token = session_id_var.set(str(session_id))
        try:
            async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
                memory = SessionService(session)
                owner = await memory.owned(student_id, session_id, lock=True)
                if owner.ended_at is not None:
                    raise SessionClosedError("Session is closed")
                assessment = AssignmentService(session)
                assignment = await assessment.owned(student_id, session_id, submission.assignment_id)
                replay = await assessment.replay(student_id, session_id, submission)
                mastery = MasteryService(session)
                if replay is not None:
                    return AnswerResult(**replay.model_dump(), mastery=await mastery.for_attempt(student_id, replay.attempt_id))
                topic = await assessment.topic(assignment, owner.subject_id)
                record = await memory.resume(student_id, session_id)
                state = TutoringState(
                    student_id=student_id, session_id=session_id, subject_code=record.subject_code,
                    student_message=submission.answer, intent=Intent.ANSWER,
                    current_topic_code=topic.code, active_exercise_id=assignment.exercise_id,
                )

                async def evaluate(_state: TutoringState) -> AssessmentRecord:
                    return await assessment.evaluate(
                        student_id, session_id, owner.subject_id, submission, self.evaluator,
                    )

                async def update(state: TutoringState) -> UUID:
                    if state.assessment is None:
                        raise MentorOSError("No evaluated attempt to update mastery")
                    change = await mastery.apply(student_id, session_id, state.assessment.attempt_id)
                    await LearningMemoryService(session).record(
                        student_id, session_id, state.assessment.attempt_id, change,
                    )
                    return change.update_id

                saver = await transactional_saver(connection)
                graph = build_tutoring_graph(
                    PostgresContextLoader(session), checkpointer=saver, answer_handler=evaluate,
                    memory_handler=update,
                )
                result = TutoringState.model_validate(await graph.ainvoke(
                    state.model_dump(), config=self._config(student_id, session_id), durability="sync",
                ))
                await memory.append_message(student_id, session_id, role="student", content=submission.answer)
                if result.assessment is None:
                    raise MentorOSError("Answer graph returned no assessment")
                return AnswerResult(
                    **result.assessment.model_dump(),
                    mastery=await mastery.for_attempt(student_id, result.assessment.attempt_id),
                )
        finally:
            session_id_var.reset(token)
