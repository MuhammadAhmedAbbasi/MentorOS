"""Public memory records contain no checkpoint internals or assessment material."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemorySchema(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", from_attributes=True)


class CreateSession(MemorySchema):
    subject_code: str = Field(min_length=1, max_length=64)


class SessionRecord(MemorySchema):
    id: UUID
    student_id: UUID
    subject_code: str
    started_at: datetime
    ended_at: datetime | None


class MessageInput(MemorySchema):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message must not be blank")
        return value


class MessageRecord(MemorySchema):
    id: UUID
    sequence: int
    role: Literal["student", "assistant"]
    content: str
    created_at: datetime
