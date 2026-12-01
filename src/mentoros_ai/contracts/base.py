"""Versioned JSON contracts for authenticated backend services only."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Code = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")]
Version = Annotated[str, Field(min_length=1, max_length=64)]
Count = Annotated[int, Field(ge=0, le=1_000_000, strict=True)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Scope(Contract):
    student_id: UUID
    session_id: UUID
    subject_code: Code


class Operation(Scope):
    contract_version: Literal["1"] = "1"
    request_id: UUID
    snapshot_version: Version
    topic_id: UUID
    topic_code: Code


class ProposalResponse(Contract):
    contract_version: Literal["1"] = "1"
    request_id: UUID
    snapshot_version: Version
    persistence: Literal["not_committed"] = "not_committed"
