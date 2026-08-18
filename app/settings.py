"""Единственный источник конфигурации.

Читается один раз при старте (`@lru_cache`), в рантайме `.env` не трогаем.
Вложенные секции задаются переменными вида `DB__DSN`, `LLM__PROVIDER`.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseModel):
    dsn: str = "postgresql://app:app@localhost:5432/app"
    pool_size: int = 5
    max_overflow: int = 5
    echo: bool = False

    @property
    def async_dsn(self) -> str:
        """DSN для SQLAlchemy: тот же psycopg3, но в async-режиме."""
        return self.dsn.replace("postgresql://", "postgresql+psycopg://", 1)


class LLMSettings(BaseModel):
    provider: Literal["fake", "anthropic"] = "fake"
    model: str = "claude-opus-5"
    fast_model: str = "claude-haiku-4-5"
    api_key: str | None = None
    max_tokens: int = 4096
    timeout_s: float = 60.0
    # temperature сознательно отсутствует: Claude Opus 5 / Sonnet 5 отклоняют
    # этот параметр с 400. Поведение модели задаётся промптом.


class AgentSettings(BaseModel):
    checkpointer: Literal["memory", "postgres"] = "postgres"
    schema_name: str = "langgraph"
    history_limit: int = 20
    recursion_limit: int = 25


class ObservabilitySettings(BaseModel):
    """Langfuse. Пока ключей нет — коллбэки пустые, трейсинг выключен."""

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    # Для self-hosted — свой адрес, внутри compose это http://langfuse-web:3000.
    langfuse_host: str = "https://cloud.langfuse.com"

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    env: Literal["dev", "prod", "test"] = "dev"
    debug: bool = False
    log_level: str = "INFO"

    # Пусто → авторизация выключена. В prod обязательно задать.
    api_token: str | None = None
    # Пока сервис одноарендный, но tenant_id протянут через всю модель данных,
    # чтобы не переделывать схему и индексы задним числом.
    default_tenant: str = "default"

    sse_ping_interval_s: int = 15

    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    obs: ObservabilitySettings = Field(default_factory=ObservabilitySettings)


@lru_cache
def get_settings() -> Settings:
    return Settings()
