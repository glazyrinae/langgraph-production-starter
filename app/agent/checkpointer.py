"""Выбор чекпоинтера: память или PostgreSQL.

`memory`   — состояние живёт в процессе. Тесты и запуск без БД.
`postgres` — состояние в PostgreSQL, переживает рестарт контейнера.

Таблицы чекпоинтера создаёт сама библиотека (`saver.setup()`), в отдельной
схеме — она подставляется через `search_path` в строке подключения. Alembic
работает только со схемой `public` и эти таблицы не видит, поэтому автогенерация
миграций никогда не попытается их удалить.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import quote

import psycopg
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.settings import Settings


def scoped_dsn(dsn: str, schema: str) -> str:
    """Добавляет в DSN `options=-csearch_path=<schema>`."""
    separator = "&" if "?" in dsn else "?"
    return f"{dsn}{separator}options={quote(f'-csearch_path={schema}')}"


def ensure_schema(dsn: str, schema: str) -> None:
    """Создаёт схему под таблицы чекпоинтера. Идемпотентно."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[BaseCheckpointSaver]:
    if settings.agent.checkpointer == "memory":
        yield InMemorySaver()
        return

    dsn = scoped_dsn(settings.db.dsn, settings.agent.schema_name)
    async with AsyncPostgresSaver.from_conn_string(dsn) as saver:
        yield saver
