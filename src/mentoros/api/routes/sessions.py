"""Development-only session API; ownership is checked by services before any state access."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from mentoros.api.dependencies.identity import development_student_id
from mentoros.domains.memory.schemas import CreateSession, SessionRecord
from mentoros.domains.tutoring.schemas.sessions import SessionView, TurnResult, TutoringTurn
from mentoros.domains.tutoring.services.sessions import TutoringSessions
from mentoros.infrastructure.database.checkpoints import get_checkpoint_engine

router = APIRouter(prefix="/sessions", tags=["sessions"])
StudentIdentity = Annotated[UUID, Depends(development_student_id)]


def session_application() -> TutoringSessions:
    return TutoringSessions(get_checkpoint_engine())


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
