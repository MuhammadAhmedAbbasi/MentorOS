"""Read-only learning progress for the current development identity."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from mentoros.api.routes.sessions import Application, StudentIdentity
from mentoros.domains.memory.learning_schemas import LearningEventPage, MisconceptionMemory
from mentoros.domains.memory.mastery_schemas import ProgressHistory, TopicProgress

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("/learning-events", response_model=LearningEventPage)
async def learning_events(
    student_id: StudentIdentity, application: Application,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    before_id: Annotated[int | None, Query(gt=0)] = None,
) -> LearningEventPage:
    return await application.learning_events(student_id, limit=limit, before_id=before_id)


@router.get("/{subject_code}/{topic_code}/misconceptions", response_model=MisconceptionMemory)
async def confirmed_misconceptions(
    subject_code: str, topic_code: str, student_id: StudentIdentity, application: Application,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    after_id: UUID | None = None,
) -> MisconceptionMemory:
    return await application.misconceptions(student_id, subject_code, topic_code, limit=limit, after_id=after_id)


@router.get("/{subject_code}/{topic_code}", response_model=TopicProgress)
async def topic_progress(
    subject_code: str, topic_code: str, student_id: StudentIdentity, application: Application,
) -> TopicProgress:
    return await application.progress(student_id, subject_code, topic_code)


@router.get("/{subject_code}/{topic_code}/history", response_model=ProgressHistory)
async def topic_history(
    subject_code: str, topic_code: str, student_id: StudentIdentity, application: Application,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    before_sequence: Annotated[int | None, Query(gt=0)] = None,
) -> ProgressHistory:
    return await application.progress_history(
        student_id, subject_code, topic_code, limit=limit, before_sequence=before_sequence,
    )
