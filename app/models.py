"""Доменные таблицы приложения.

Важно: таблицы чекпоинтера LangGraph здесь НЕ описаны — ими владеет
сама библиотека, они живут в отдельной схеме (см. app/agent/checkpointer.py)
и Alembic их не видит.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

EMBEDDING_DIM = 1536


class Thread(Base):
    """Диалог. Владеет `tenant_id`; в граф уходит только `id` как thread_id."""

    __tablename__ = "threads"

    id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str | None] = mapped_column(String(256), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (Index("ix_threads_tenant_created", "tenant_id", "created_at"),)


class Document(Base):
    """Задел под RAG: pgvector в том же PostgreSQL.

    Таблица и индекс создаются сразу, узел ретрива в граф пока не подключён —
    добавить `tenant_id` в векторный индекс задним числом = перестройка индекса
    на живых данных, поэтому закладываем сейчас.
    """

    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str | None] = mapped_column(String(512), default=None)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
