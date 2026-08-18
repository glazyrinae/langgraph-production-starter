"""Диалог: обычный ответ и стрим по токенам."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from app.deps import GraphDep, PrincipalDep, SessionDep, SettingsDep
from app.schemas import ChatRequest, ChatResponse
from app.services import chat as chat_service
from app.services import threads as thread_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    graph: GraphDep,
    settings: SettingsDep,
    principal: PrincipalDep,
    session: SessionDep,
) -> ChatResponse:
    thread_id = payload.thread_id or uuid.uuid4()
    await thread_service.ensure_thread(session, thread_id, principal.tenant_id)

    content = await chat_service.complete(
        graph, settings, thread_id, principal.tenant_id, payload.message
    )
    return ChatResponse(thread_id=thread_id, content=content)


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    graph: GraphDep,
    settings: SettingsDep,
    principal: PrincipalDep,
    session: SessionDep,
) -> EventSourceResponse:
    thread_id = payload.thread_id or uuid.uuid4()
    await thread_service.ensure_thread(session, thread_id, principal.tenant_id)

    return EventSourceResponse(
        chat_service.stream(graph, settings, thread_id, principal.tenant_id, payload.message),
        ping=settings.sse_ping_interval_s,
        # Nginx и прочие прокси иначе буферизуют поток и стрима не видно.
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )
