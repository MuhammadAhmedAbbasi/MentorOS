"""Identical ownership/snapshot contracts for synthetic and future Java context."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from mentoros_ai.adapters.http_backend import HTTPBackendContextLoader
from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import synthetic_context
from mentoros_ai.contracts.context import ContextRequest
from mentoros_ai.core.config import Settings
from mentoros_ai.core.exceptions import (
    BackendUnavailableError,
    ContextMismatchError,
    SessionNotFoundError,
)


@pytest.fixture(params=["memory", "http"])
async def adapter(request):
    context = synthetic_context()
    query = ContextRequest(**context.model_dump(include={
        "student_id", "session_id", "subject_code", "topic_code", "snapshot_version",
        "active_exercise_id",
    }))
    if request.param == "memory":
        yield InMemoryContextLoader([context]), context, query
    else:
        def serve(req):
            assert req.headers["Authorization"] == "Bearer injected-backend-token"
            assert req.url.path == "/internal/v1/learning-context"
            assert req.extensions["timeout"]["read"] == 2
            incoming = ContextRequest.model_validate_json(req.content)
            if (incoming.student_id, incoming.session_id, incoming.subject_code, incoming.topic_code) != (
                context.student_id, context.session_id, context.subject_code, context.topic_code,
            ):
                return httpx.Response(404)
            return httpx.Response(200, json=context.model_dump(mode="json"))
        async with httpx.AsyncClient(
            base_url="https://backend.invalid", transport=httpx.MockTransport(serve),
        ) as client:
            yield HTTPBackendContextLoader(
                client, token_provider=lambda: "injected-backend-token", timeout_seconds=2,
            ), context, query


async def test_adapter_returns_scoped_validated_context(adapter):
    loader, context, query = adapter
    assert await loader.load(query) == context


@pytest.mark.parametrize("field,value", [
    ("student_id", uuid4()), ("session_id", uuid4()),
    ("subject_code", "physics"), ("topic_code", "other_topic"),
])
async def test_adapter_cannot_load_another_scope(adapter, field, value):
    loader, _, query = adapter
    with pytest.raises(SessionNotFoundError):
        await loader.load(query.model_copy(update={field: value}))


@pytest.mark.parametrize("patch", [
    {"snapshot_version": "stale"}, {"active_exercise_id": uuid4()},
])
async def test_adapter_checks_snapshot_and_exercise_membership(adapter, patch):
    loader, _, query = adapter
    with pytest.raises(ContextMismatchError):
        await loader.load(query.model_copy(update=patch))


@pytest.mark.parametrize("status,error", [
    (401, ContextMismatchError), (403, ContextMismatchError), (404, SessionNotFoundError),
    (429, BackendUnavailableError), (500, BackendUnavailableError),
    (302, BackendUnavailableError), (204, BackendUnavailableError),
])
async def test_http_status_failures_have_no_fallback(status, error):
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(
        lambda request: httpx.Response(status, text="private backend text"),
    )) as client:
        with pytest.raises(error) as caught:
            await HTTPBackendContextLoader(client, token_provider=lambda: "token").load(
                ContextRequest(**synthetic_context().model_dump(include={
                    "student_id", "session_id", "subject_code", "topic_code",
                })),
            )
        assert "private" not in str(caught.value)


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("private"), httpx.ConnectError("private")])
async def test_http_network_failure_is_sanitized(failure):
    def fail(request):
        raise failure
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(fail)) as client:
        with pytest.raises(BackendUnavailableError, match="contract validation"):
            await HTTPBackendContextLoader(client, token_provider=lambda: "token").load(
                ContextRequest(student_id=uuid4(), session_id=uuid4(), subject_code="math"),
            )


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="not json private"),
    httpx.Response(200, json={"student_id": "private"}),
    httpx.Response(200, content=b"x" * 262145),
])
async def test_http_invalid_or_oversized_context_is_rejected(response):
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(
        lambda request: response,
    )) as client:
        with pytest.raises(BackendUnavailableError):
            await HTTPBackendContextLoader(client, token_provider=lambda: "token").load(
                ContextRequest(student_id=uuid4(), session_id=uuid4(), subject_code="math"),
            )


async def test_http_rejects_cross_student_response():
    context = synthetic_context()
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json=context.model_dump(mode="json")),
    )) as client:
        with pytest.raises(ContextMismatchError):
            await HTTPBackendContextLoader(client, token_provider=lambda: "token").load(
                ContextRequest(student_id=uuid4(), session_id=context.session_id,
                               subject_code=context.subject_code),
            )


async def test_missing_backend_auth_fails_before_network():
    def forbidden(request):
        pytest.fail("Unauthenticated adapter called backend")
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(forbidden)) as client:
        with pytest.raises(BackendUnavailableError):
            await HTTPBackendContextLoader(client, token_provider=lambda: "").load(
                ContextRequest(student_id=uuid4(), session_id=uuid4(), subject_code="math"),
            )


def test_mock_production_and_invalid_fixture_rejected():
    with pytest.raises(ValueError, match="development-only"):
        InMemoryContextLoader(environment="production")
    with pytest.raises(ValidationError):
        InMemoryContextLoader([synthetic_context().model_copy(update={"snapshot_version": ""})])
    with pytest.raises(ValidationError, match="development-only"):
        Settings(_env_file=None, app_env="production", backend_mode="mock")


@pytest.mark.parametrize("patch", [
    {"service_token": "short"}, {"backend_token": ""}, {"backend_base_url": "http://backend.invalid"},
])
def test_production_requires_secrets_and_tls(patch):
    values = {"app_env": "production", "backend_mode": "http", "service_token": "s" * 32,
                  "backend_token": "b" * 32, "backend_base_url": "https://backend.invalid"}
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**values, **patch})


async def test_backend_total_deadline_and_cancellation():
    cancelled = asyncio.Event()

    async def blocked(request):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    query = ContextRequest(student_id=uuid4(), session_id=uuid4(), subject_code="math")
    async with httpx.AsyncClient(base_url="https://backend.invalid", transport=httpx.MockTransport(blocked)) as client:
        loader = HTTPBackendContextLoader(client, token_provider=lambda: "token", timeout_seconds=0.05)
        with pytest.raises(BackendUnavailableError):
            await loader.load(query)
        assert cancelled.is_set()
        task = asyncio.create_task(loader.load(query))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
