"""Provider-specific construction stays here; graph nodes depend on BaseChatModel."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama

from mentoros_ai.core.config import Settings, get_settings


def get_chat_model(settings: Settings | None = None) -> BaseChatModel:
    """Construct without contacting Ollama. Use invoke_chat_model for bounded calls."""
    settings = settings or get_settings()
    if settings.llm_provider != "ollama":
        raise ValueError(
            f"Unsupported LLM provider {settings.llm_provider!r}; supported provider: ollama"
        )
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        client_kwargs={"timeout": settings.llm_timeout_seconds},
    )
