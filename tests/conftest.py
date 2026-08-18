from __future__ import annotations

import pytest

from app.settings import AgentSettings, LLMSettings, Settings


@pytest.fixture
def settings() -> Settings:
    """Настройки для тестов: фейковая модель, состояние в памяти, .env игнорируем."""
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="test",
        llm=LLMSettings(provider="fake"),
        agent=AgentSettings(checkpointer="memory"),
    )
