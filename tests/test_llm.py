"""Provider configuration and failure bounds, with no Ollama server or model download."""

import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage
from langchain_ollama import ChatOllama
from ollama import ResponseError
from pydantic import ValidationError

from mentoros.core.config import Settings, get_settings
from mentoros.core.exceptions import LLMInvocationError
from mentoros.infrastructure.llm.base import invoke_chat_model
from mentoros.infrastructure.llm.provider import get_chat_model


def settings(**overrides):
    return Settings(_env_file=None, **overrides)


def test_ollama_factory_uses_configuration_without_contacting_server():
    model = get_chat_model(settings(
        llm_provider="ollama", llm_model="custom-model", ollama_base_url="http://127.0.0.1:1",
        llm_timeout_seconds=7,
    ))
    assert isinstance(model, ChatOllama)
    assert isinstance(model, BaseChatModel)
    assert model.model == "custom-model"
    assert model.base_url == "http://127.0.0.1:1"
    assert model.client_kwargs == {"timeout": 7}


def test_factory_reads_cached_application_settings(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "from-environment")
    get_settings.cache_clear()
    try:
        assert get_chat_model().model == "from-environment"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("provider", ["unsupported", "anthropic"])
def test_unknown_provider_error(provider):
    with pytest.raises(ValueError, match=f"Unsupported LLM provider '{provider}'"):
        get_chat_model(settings(llm_provider=provider))


@pytest.mark.parametrize("overrides", [
    {"llm_model": " "}, {"llm_provider": ""},
    {"llm_timeout_seconds": 0}, {"llm_timeout_seconds": 301},
    {"llm_max_retries": -1}, {"llm_max_retries": 6},
    {"ollama_base_url": "file:///tmp/ollama"}, {"ollama_base_url": "http://"},
    {"ollama_base_url": "http://name:secret@localhost:11434"},
    {"ollama_base_url": "http://localhost:invalid"},
    {"ollama_base_url": "http://invalid host:11434"},
])
def test_invalid_configuration_rejected(overrides):
    with pytest.raises(ValidationError):
        settings(**overrides)


async def test_replaceable_model():
    model = FakeListChatModel(responses=["controlled response"])
    response = await invoke_chat_model(model, "synthetic prompt", settings=settings())
    assert response.content == "controlled response"


@pytest.fixture
def no_backoff(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("mentoros.infrastructure.llm.base.asyncio.sleep", sleep)
    return sleep


@pytest.mark.parametrize("failure", [
    TimeoutError(), ConnectionError(), httpx.ConnectError("unreachable"),
    ResponseError("busy", status_code=503), ResponseError("rate limited", status_code=429),
])
async def test_transient_failures_retry_boundedly_and_recover(failure, no_backoff):
    model = AsyncMock(spec=BaseChatModel)
    model.ainvoke.side_effect = [failure, AIMessage(content="ok")]
    config = {"tags": ["synthetic"]}
    response = await invoke_chat_model(model, "test", settings=settings(), config=config)
    assert response.content == "ok"
    assert model.ainvoke.await_count == 2
    assert model.ainvoke.call_args.kwargs["config"] == config
    no_backoff.assert_awaited_once_with(0.25)


@pytest.mark.parametrize("retries", [0, 2])
async def test_retry_exhaustion_has_no_prompt_in_public_error(retries, no_backoff):
    model = AsyncMock(spec=BaseChatModel)
    model.ainvoke.side_effect = httpx.ReadTimeout("private student answer")
    with pytest.raises(LLMInvocationError) as captured:
        await invoke_chat_model(model, "private prompt", settings=settings(llm_max_retries=retries))
    assert model.ainvoke.await_count == 1 + retries
    assert no_backoff.await_count == retries
    assert "private" not in captured.value.message


@pytest.mark.parametrize("failure", [
    ResponseError("missing model", status_code=404),
    ResponseError("unauthorized", status_code=401), ValueError("malformed output"),
    httpx.HTTPStatusError(
        "bad request", request=httpx.Request("POST", "http://localhost"),
        response=httpx.Response(400),
    ),
])
async def test_nontransient_failures_do_not_retry(failure, no_backoff):
    model = AsyncMock(spec=BaseChatModel)
    model.ainvoke.side_effect = failure
    with pytest.raises(LLMInvocationError):
        await invoke_chat_model(model, "test", settings=settings())
    model.ainvoke.assert_awaited_once()
    no_backoff.assert_not_awaited()


async def test_actual_async_timeout_cancels_model_call():
    cancelled = asyncio.Event()

    async def blocked(*args, **kwargs):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    model = AsyncMock(spec=BaseChatModel)
    model.ainvoke.side_effect = blocked
    with pytest.raises(LLMInvocationError):
        await invoke_chat_model(
            model, "test", settings=settings(llm_timeout_seconds=1, llm_max_retries=0)
        )
    assert cancelled.is_set()
    model.ainvoke.assert_awaited_once()


async def test_cancellation_propagates_without_retry(no_backoff):
    model = AsyncMock(spec=BaseChatModel)
    model.ainvoke.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await invoke_chat_model(model, "test", settings=settings())
    model.ainvoke.assert_awaited_once()
    no_backoff.assert_not_awaited()
