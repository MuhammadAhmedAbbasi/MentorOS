"""Provider-specific construction stays here; graph nodes depend on BaseChatModel."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama

from mentoros_ai.core.config import Settings, get_settings, reject_content_tracing


def get_chat_model(settings: Settings | None = None) -> BaseChatModel:
    """Construct without contacting Ollama. Use invoke_chat_model for bounded calls."""
    settings = Settings.model_validate((settings or get_settings()).model_dump())
    reject_content_tracing()
    if settings.teaching_mode != "llm":
        raise ValueError("Model construction requires explicit development LLM teaching mode")
    if settings.llm_provider != "ollama":
        raise ValueError(
            f"Unsupported LLM provider {settings.llm_provider!r}; supported provider: ollama"
        )
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        client_kwargs={"timeout": settings.llm_timeout_seconds},
    )
