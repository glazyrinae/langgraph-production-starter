"""Трейсинг через Langfuse.

Коллбэки прокидываются в каждый вызов графа (см. app/services/chat.py),
поэтому включение трейсинга — это только ключи в .env:

    OBS__LANGFUSE_PUBLIC_KEY=pk-lf-...
    OBS__LANGFUSE_SECRET_KEY=sk-lf-...
    OBS__LANGFUSE_HOST=https://cloud.langfuse.com

Без ключей функция возвращает пустой список: ни импорта langfuse, ни сети.
Атрибуты трейса (session, user) едут не отсюда, а из `metadata` в
RunnableConfig — их читает сам хендлер.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.settings import Settings


@lru_cache(maxsize=1)
def _init_client(public_key: str, secret_key: str, base_url: str, environment: str) -> None:
    """Клиент — синглтон на процесс: он держит очередь спанов и фоновый флашер.

    Создаём его один раз; `CallbackHandler` ниже находит его сам через
    `get_client()`, поэтому наружу возвращать нечего.
    """
    from langfuse import Langfuse

    Langfuse(
        public_key=public_key,
        secret_key=secret_key,
        base_url=base_url,
        environment=environment,
    )


def get_callbacks(settings: Settings, **context: Any) -> list[Any]:
    public_key = settings.obs.langfuse_public_key
    secret_key = settings.obs.langfuse_secret_key
    if not (public_key and secret_key):
        return []

    # Импорт внутри функции: без ключей langfuse не трогаем вообще.
    from langfuse.langchain import CallbackHandler

    _init_client(public_key, secret_key, settings.obs.langfuse_host, settings.env)
    # Хендлер хранит состояние одного прогона — новый на каждый вызов графа.
    return [CallbackHandler()]
