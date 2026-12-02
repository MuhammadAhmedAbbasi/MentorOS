"""Sanitized HTTP errors; no rejected inputs, reference keys or exception text."""

from typing import Literal
from uuid import UUID

from mentoros_ai.contracts.base import Contract


class ErrorDetail(Contract):
    code: Literal[
        "service_unauthorized", "context_mismatch", "context_unavailable", "backend_unavailable",
        "invalid_request", "invalid_evidence", "request_too_large", "internal_error",
        "assessment_configuration_invalid", "llm_invocation_failed",
        "attempt_already_observed",
    ]
    request_id: UUID | None


class ErrorResponse(Contract):
    error: ErrorDetail


class HealthResponse(Contract):
    status: Literal["ok"] = "ok"
    service: Literal["mentoros-ai"] = "mentoros-ai"
    contract_version: Literal["1"] = "1"
