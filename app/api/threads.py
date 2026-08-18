"""История диалогов. Сообщения читаются из чекпоинтера, список — из своей таблицы."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status

from app.deps import GraphDep, PrincipalDep, SessionDep, SettingsDep
from app.schemas import MessageOut, ThreadOut
from app.services import chat as chat_service
from app.services import threads as thread_service
from app.sse import message_text

router = APIRouter(prefix="/threads", tags=["threads"])

_ROLES = {"human": "human", "ai": "ai", "system": "system", "tool": "tool"}


@router.get("", response_model=list[ThreadOut])
async def list_threads(
    principal: PrincipalDep,
    session: SessionDep,
) -> list[ThreadOut]:
    rows = await thread_service.list_threads(session, principal.tenant_id)
    return [
        ThreadOut(thread_id=t.id, title=t.title, created_at=t.created_at, messages=[]) for t in rows
    ]


@router.get("/{thread_id}", response_model=ThreadOut)
async def get_thread(
    thread_id: uuid.UUID,
    graph: GraphDep,
    settings: SettingsDep,
    principal: PrincipalDep,
    session: SessionDep,
) -> ThreadOut:
    thread = await thread_service.get_thread(session, thread_id, principal.tenant_id)
    if thread is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found")

    messages = await chat_service.history(graph, settings, thread_id, principal.tenant_id)
    return ThreadOut(
        thread_id=thread.id,
        title=thread.title,
        created_at=thread.created_at,
        messages=[
            MessageOut(
                role=_ROLES.get(getattr(m, "type", ""), "ai"),  # type: ignore[arg-type]
                content=message_text(m.content),
            )
            for m in messages
        ],
    )
