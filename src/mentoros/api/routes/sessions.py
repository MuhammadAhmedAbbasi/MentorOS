"""Development-only session API; ownership is checked by services before any state access."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from mentoros.api.dependencies.identity import development_student_id
from mentoros.domains.assessment.evaluator import MathEvaluator
from mentoros.domains.assessment.schemas import (
    AnswerSubmission,
    AssignedExercise,
    AssignExercise,
)
from mentoros.domains.memory.schemas import CreateSession, SessionRecord
from mentoros.domains.tutoring.schemas.sessions import (
    AnswerResult,
    SessionView,
    TurnResult,
    TutoringTurn,
)
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.infrastructure.database.checkpoints import get_checkpoint_engine

router = APIRouter(prefix="/sessions", tags=["sessions"])
StudentIdentity = Annotated[UUID, Depends(development_student_id)]


async def session_application(request: Request) -> TutoringSessions:
    # One bounded evaluator per application loop; never share an asyncio semaphore across restarts.
    if not hasattr(request.app.state, "math_evaluator"):
        request.app.state.math_evaluator = MathEvaluator()
    return TutoringSessions(get_checkpoint_engine(), evaluator=request.app.state.math_evaluator)


Application = Annotated[TutoringSessions, Depends(session_application)]


@router.post("", response_model=SessionRecord, status_code=201)
async def create_session(
    body: CreateSession, student_id: StudentIdentity, application: Application,
) -> SessionRecord:
    return await application.create(student_id, body.subject_code)


@router.get("/{session_id}", response_model=SessionView)
async def resume_session(
    session_id: UUID, student_id: StudentIdentity, application: Application,
) -> SessionView:
    return await application.resume(student_id, session_id)


@router.post("/{session_id}/messages", response_model=TurnResult, status_code=201)
async def send_message(
    session_id: UUID, body: TutoringTurn, student_id: StudentIdentity, application: Application,
) -> TurnResult:
    return await application.turn(student_id, session_id, body)


@router.post("/{session_id}/exercises", response_model=AssignedExercise, status_code=201)
async def assign_exercise(
    session_id: UUID, body: AssignExercise, student_id: StudentIdentity, application: Application,
) -> AssignedExercise:
    return await application.assign(student_id, session_id, body)


@router.post("/{session_id}/answer", response_model=AnswerResult)
async def submit_answer(
    session_id: UUID, body: AnswerSubmission, student_id: StudentIdentity, application: Application,
) -> AnswerResult:
    return await application.answer(student_id, session_id, body)
