"""Typed future Java context client. Failure never falls back to synthetic data."""

import asyncio
from collections.abc import Callable

import httpx
from pydantic import ValidationError

from mentoros_ai.contracts.context import ContextRequest, LearningContext, validate_scope
from mentoros_ai.core.exceptions import (
    BackendUnavailableError,
    ContextMismatchError,
    SessionNotFoundError,
)


class HTTPBackendContextLoader:
    def __init__(
        self, client: httpx.AsyncClient, *, token_provider: Callable[[], str],
        timeout_seconds: float = 3,
    ):
        if not 0 < timeout_seconds <= 15:
            raise ValueError("Backend timeout must be bounded")
        self.client = client
        self.token_provider = token_provider
        self.timeout = timeout_seconds

    async def load(self, request: ContextRequest) -> LearningContext:
        token = self.token_provider()
        if not token:
            raise BackendUnavailableError("Backend credentials are unavailable")
        try:
            async with asyncio.timeout(self.timeout), self.client.stream(
                "POST", "/internal/v1/learning-context", json=request.model_dump(mode="json"),
                headers={"Authorization": f"Bearer {token}"}, timeout=self.timeout,
                follow_redirects=False,
            ) as response:
                if response.status_code in {401, 403}:
                    raise ContextMismatchError("Backend denied context access")
                if response.status_code == 404:
                    raise SessionNotFoundError("Context unavailable")
                if response.status_code != 200:
                    raise BackendUnavailableError("Backend context failed")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 262144:
                        raise BackendUnavailableError("Backend context exceeds contract limit")
            context = LearningContext.model_validate_json(bytes(data))
            return validate_scope(context, request)
        except (TimeoutError, httpx.HTTPError, ValidationError, ValueError):
            raise BackendUnavailableError("Backend context failed contract validation") from None
