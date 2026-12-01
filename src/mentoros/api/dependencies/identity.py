"""Explicit local development identity stub; unavailable in production."""

from uuid import UUID

from fastapi import HTTPException, Request

from mentoros.core.config import get_settings
from mentoros.core.exceptions import DevelopmentIdentityError


async def development_student_id(request: Request) -> UUID:
    settings = get_settings()
    if settings.app_env != "development":
        raise DevelopmentIdentityError("Session endpoints require real authentication outside development")
    value = request.headers.get(settings.student_id_header)
    if not value:
        raise HTTPException(status_code=422, detail="A valid student UUID header is required")
    try:
        return UUID(value)
    except ValueError:
        raise HTTPException(status_code=422, detail="A valid student UUID header is required") from None
