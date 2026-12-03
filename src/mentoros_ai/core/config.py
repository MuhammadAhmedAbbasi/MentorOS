"""Service configuration; no database settings or anonymous internal access."""

import os
from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, TypeAdapter, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def reject_content_tracing() -> None:
    """Fail closed before constructing/invoking a model with content tracing."""
    if any(os.environ.get(name, "").strip().lower() in {"true", "1", "yes", "on"}
           for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING")):
        raise ValueError("External content tracing is not approved")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", case_sensitive=False, hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    backend_mode: Literal["mock", "http"] = "mock"
    service_token: SecretStr = Field(default=SecretStr(""), repr=False)
    backend_token: SecretStr = Field(default=SecretStr(""), repr=False)
    backend_base_url: str = "http://localhost:8080"
    backend_timeout_seconds: float = Field(default=3, gt=0, le=15)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    llm_provider: str = "ollama"
    llm_model: str = Field(default="qwen2.5:3b", min_length=1)
    teaching_mode: Literal["llm", "authored", "disabled"] | None = None
    llm_timeout_seconds: int = Field(default=60, gt=0, le=300)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    ollama_base_url: str = "http://localhost:11434"
    sympy_timeout_seconds: int = Field(default=5, gt=0, le=30)

    @field_validator("llm_model", "llm_provider")
    @classmethod
    def nonblank_llm_setting(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("LLM settings must not be blank")
        return value.strip()

    @field_validator("ollama_base_url", "backend_base_url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        parts = TypeAdapter(AnyHttpUrl).validate_python(value)
        if parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError("Service URLs must not include credentials, query, or fragment")
        return str(parts).rstrip("/")

    @model_validator(mode="after")
    def production_boundary(self) -> "Settings":
        if self.teaching_mode is None:
            self.teaching_mode = "authored" if self.app_env == "production" else "llm"
        if self.app_env == "production":
            if self.backend_mode == "mock":
                raise ValueError("Mock mode is development-only")
            if len(self.service_token.get_secret_value().strip()) < 32:
                raise ValueError("Production requires a service token of at least 32 characters")
            if len(self.backend_token.get_secret_value().strip()) < 32:
                raise ValueError("Production requires a backend token of at least 32 characters")
            if self.service_token.get_secret_value() == self.backend_token.get_secret_value():
                raise ValueError("Inbound and outbound service tokens must differ")
            if not self.backend_base_url.startswith("https://"):
                raise ValueError("Production backend calls require HTTPS")
            if self.teaching_mode == "llm":
                raise ValueError("Production free-form teaching is blocked pending educational review")
            reject_content_tracing()
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
