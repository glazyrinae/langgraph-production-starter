"""Единственная точка вызова графа.

Слой полностью асинхронный — так его сможет переиспользовать не только HTTP,
но и фоновый воркер, если он появится: в Celery-таске вызов оборачивается
мостом в долгоживущий event loop, а логика не дублируется.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from app.logging import get_logger
from app.observability import get_callbacks
from app.settings import Settings
from app.sse import done_event, error_event, message_text, node_event, token_event

log = get_logger(__name__)


def build_config(settings: Settings, thread_id: uuid.UUID, tenant_id: str) -> RunnableConfig:
    return {
        "configurable": {"thread_id": str(thread_id)},
        "callbacks": get_callbacks(settings, thread_id=str(thread_id), tenant_id=tenant_id),
        "recursion_limit": settings.agent.recursion_limit,
        "metadata": {
            "tenant_id": tenant_id,
            "thread_id": str(thread_id),
            # Эти два ключа Langfuse забирает из metadata сам: диалог становится
            # сессией трейса, арендатор — пользователем. Без ключей Langfuse
            # это просто метаданные прогона.
            "langfuse_session_id": str(thread_id),
            "langfuse_user_id": tenant_id,
        },
    }


async def complete(
    graph: Any,
    settings: Settings,
    thread_id: uuid.UUID,
    tenant_id: str,
    message: str,
) -> str:
    """Обычный ответ, без стрима."""
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content=message)]},
        config=build_config(settings, thread_id, tenant_id),
    )
    return message_text(result["messages"][-1].content)


async def stream(
    graph: Any,
    settings: Settings,
    thread_id: uuid.UUID,
    tenant_id: str,
    message: str,
) -> AsyncIterator[dict[str, str]]:
    """Ответ по токенам в виде готовых SSE-событий.

    `stream_mode=["updates", "messages"]`:
      * updates  — переходы между нодами графа;
      * messages — токены модели (LangGraph снимает их с коллбэков сам).
    """
    config = build_config(settings, thread_id, tenant_id)
    try:
        async for mode, payload in graph.astream(
            {"messages": [HumanMessage(content=message)]},
            config=config,
            stream_mode=["updates", "messages"],
        ):
            if mode == "updates":
                for node_name in payload:
                    yield node_event(node_name)
            elif mode == "messages":
                chunk, _meta = payload
                # В этот режим попадают ЛЮБЫЕ сообщения из нод, включая системный
                # промпт, который prepare кладёт в model_input. Наружу отдаём
                # только ответ модели.
                # Проверяем именно isinstance: у AIMessageChunk поле `type`
                # равно "AIMessageChunk", а не "ai".
                if not isinstance(chunk, AIMessage):
                    continue
                if text := message_text(chunk.content):
                    yield token_event(text)
    except Exception as exc:
        log.exception("graph_stream_failed", thread_id=str(thread_id))
        yield error_event(str(exc))
    finally:
        yield done_event(str(thread_id))


async def history(
    graph: Any, settings: Settings, thread_id: uuid.UUID, tenant_id: str
) -> list[Any]:
    """История диалога — читается прямо из чекпоинтера, отдельной таблицы не нужно."""
    snapshot = await graph.aget_state(build_config(settings, thread_id, tenant_id))
    return list(snapshot.values.get("messages", [])) if snapshot.values else []
