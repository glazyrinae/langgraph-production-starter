"""Реестр диалогов.

Зачем нужен, если история и так лежит в чекпоинтере: таблицами чекпоинтера
владеет LangGraph, колонку `tenant_id` туда не добавить. Поэтому связь
«диалог → арендатор» держим у себя и проверяем её ДО обращения к графу.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Thread


async def ensure_thread(session: AsyncSession, thread_id: uuid.UUID, tenant_id: str) -> Thread:
    """Регистрирует диалог за арендатором. Идемпотентно."""
    stmt = (
        insert(Thread)
        .values(id=thread_id, tenant_id=tenant_id)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await session.execute(stmt)
    await session.commit()

    thread = await session.get(Thread, thread_id)
    assert thread is not None
    return thread


async def get_thread(session: AsyncSession, thread_id: uuid.UUID, tenant_id: str) -> Thread | None:
    stmt = select(Thread).where(Thread.id == thread_id, Thread.tenant_id == tenant_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_threads(session: AsyncSession, tenant_id: str, limit: int = 50) -> list[Thread]:
    stmt = (
        select(Thread)
        .where(Thread.tenant_id == tenant_id)
        .order_by(Thread.created_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars())
