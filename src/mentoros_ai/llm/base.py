"""Bounded, async, read-only chat invocation. Never wrap tool execution or DB writes."""

import asyncio

import httpx
from langchain_core.language_models import LanguageModelInput
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableConfig
from ollama import ResponseError

from mentoros_ai.core.config import Settings, get_settings, reject_content_tracing
from mentoros_ai.core.exceptions import LLMInvocationError

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _is_transient(error: Exception) -> bool:
    if isinstance(error, (TimeoutError, ConnectionError, httpx.TransportError)):
        return True
    if isinstance(error, ResponseError):
        return error.status_code in _RETRYABLE_STATUS
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in _RETRYABLE_STATUS
    return False


async def invoke_chat_model(
    model: BaseChatModel,
    messages: LanguageModelInput,
    *,
    settings: Settings | None = None,
    config: RunnableConfig | None = None,
) -> BaseMessage:
    """At most 1 + max_retries calls, each with a timeout; cancellation propagates.

    Only transient transport/server failures retry. Tool-call messages may be
    returned, but tools are never executed here. Do not inject a model wrapper
    that executes side effects or adds its own retries.
    """
    settings = Settings.model_validate((settings or get_settings()).model_dump())
    reject_content_tracing()
    if settings.teaching_mode != "llm":
        raise ValueError("Model invocation is disabled by the teaching release mode")
    for attempt in range(settings.llm_max_retries + 1):
        try:
            async with asyncio.timeout(settings.llm_timeout_seconds):
                return await model.ainvoke(messages, config=config)
        except (TimeoutError, ConnectionError, httpx.HTTPError, ResponseError, ValueError) as error:
            if not _is_transient(error) or attempt == settings.llm_max_retries:
                # Provider errors can contain prompts or URLs. Keep public errors generic.
                raise LLMInvocationError("Chat model invocation failed") from None
            await asyncio.sleep(min(0.25 * (2 ** attempt), 2.0))
    raise AssertionError("Unreachable: retry count is nonnegative")
