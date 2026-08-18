"""DTO для HTTP-слоя. Отдельно от app/models.py — это разные вещи:
здесь контракт API, там схема таблиц.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=32_000)
    thread_id: uuid.UUID | None = Field(
        default=None, description="Не передан — будет создан новый диалог"
    )


class ChatResponse(BaseModel):
    thread_id: uuid.UUID
    content: str


class MessageOut(BaseModel):
    role: Literal["human", "ai", "system", "tool"]
    content: str


class ThreadOut(BaseModel):
    thread_id: uuid.UUID
    title: str | None = None
    created_at: datetime | None = None
    messages: list[MessageOut]


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, str] = {}
