"""Единственное место, где создаётся чат-модель.

Ноды графа никогда не конструируют модель напрямую — только через
`get_chat_model(profile)`. Это даёт подмену модели в тестах и роутинг
«дешёвая модель на классификацию / сильная на ответ» без правок графа.
"""

from __future__ import annotations

import itertools
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.settings import LLMSettings

Profile = Literal["default", "fast"]

FAKE_REPLIES = [
    "Привет! Это фейковая модель из langchain_core — она отвечает "
    "заготовленным текстом и стримит его по кусочкам. "
    "Поставь LLM__PROVIDER=anthropic, чтобы включить настоящую.",
    "Снова я, заглушка. Граф, чекпоинтер и SSE при этом работают "
    "по-настоящему: история диалога пишется в PostgreSQL.",
]


def _fake_model() -> BaseChatModel:
    # cycle — чтобы заглушка не «кончалась» после N запросов.
    messages = itertools.cycle(AIMessage(content=text) for text in FAKE_REPLIES)
    return GenericFakeChatModel(messages=messages)


def get_chat_model(settings: LLMSettings, profile: Profile = "default") -> BaseChatModel:
    if settings.provider == "fake":
        return _fake_model()

    # Импорт внутри функции: без anthropic-провайдера проект стартует
    # и тестируется, даже если пакет не установлен.
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model_name=settings.fast_model if profile == "fast" else settings.model,
        max_tokens_to_sample=settings.max_tokens,
        timeout=settings.timeout_s,
        api_key=settings.api_key,  # type: ignore[arg-type]
        stop=None,
    )
