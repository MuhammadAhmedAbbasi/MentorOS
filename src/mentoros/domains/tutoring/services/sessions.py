"""Atomic session turns around the unchanged deterministic Day 4 graph."""

from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from mentoros.core.exceptions import MentorOSError, SessionClosedError
from mentoros.core.logging import session_id_var
from mentoros.domains.memory.schemas import SessionRecord
from mentoros.domains.memory.service import SessionService, thread_id
from mentoros.domains.tutoring.graph.graph import build_tutoring_graph
from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.schemas.sessions import SessionView, TurnResult, TutoringTurn
from mentoros.domains.tutoring.services.postgres_context import PostgresContextLoader
from mentoros.infrastructure.database.checkpoints import transactional_saver


class TutoringSessions:
    """One database transaction per operation; never accepts user checkpoint configuration."""

    def __init__(self, engine: AsyncEngine):
        self.engine = engine

    @staticmethod
    def _config(student_id: UUID, session_id: UUID) -> RunnableConfig:
        return {"configurable": {"thread_id": thread_id(student_id, session_id)}}

    async def create(self, student_id: UUID, subject_code: str) -> SessionRecord:
        async with self.engine.begin() as connection, AsyncSession(bind=connection) as session:
            return await SessionService(session).create(student_id, subject_code)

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
            return SessionView(
                session=record, recent_messages=recent,
                current_topic_code=prior.current_topic_code if prior else None,
                active_exercise_id=prior.active_exercise_id if prior else None,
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
                record = await memory.resume(student_id, session_id)
                saver = await transactional_saver(connection)
                config = self._config(student_id, session_id)
                saved = await saver.aget_tuple(config)
                previous = None
                if saved:
                    previous = TutoringState.model_validate(saved.checkpoint["channel_values"])
                    self._check_identity(previous, student_id, session_id, record.subject_code)
                # Only continuity fields carry over. Every new message replaces intent,
                # requests, context and decisions, so old turn metadata cannot leak forward.
                state = TutoringState(
                    student_id=student_id, session_id=session_id, subject_code=record.subject_code,
                    student_message=turn.content, intent=turn.intent,
                    requested_action=turn.requested_action,
                    current_topic_code=(
                        turn.topic_code if "topic_code" in turn.model_fields_set
                        else previous.current_topic_code if previous else None
                    ),
                    active_exercise_id=previous.active_exercise_id if previous else None,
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
