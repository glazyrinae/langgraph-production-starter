"""Тесты агента: ни HTTP, ни PostgreSQL не нужны.

Это и есть быстрый способ «протестить модель»: граф собирается с фейковой
моделью и чекпоинтером в памяти.
"""

from __future__ import annotations

import uuid

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import build_graph
from app.services.chat import complete, stream
from app.settings import Settings
from app.sse import message_text


def _config(thread: str = "t1") -> dict:
    return {"configurable": {"thread_id": thread}}


async def test_graph_returns_answer(settings: Settings) -> None:
    graph = build_graph(settings, InMemorySaver())

    result = await graph.ainvoke({"messages": [HumanMessage(content="привет")]}, config=_config())

    last = result["messages"][-1]
    assert isinstance(last, AIMessage)
    assert message_text(last.content)


async def test_history_survives_between_calls(settings: Settings) -> None:
    """Чекпоинтер помнит диалог: второй вызов видит первый."""
    graph = build_graph(settings, InMemorySaver())

    await graph.ainvoke({"messages": [HumanMessage(content="первое")]}, config=_config("same"))
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="второе")]}, config=_config("same")
    )

    human = [m for m in result["messages"] if isinstance(m, HumanMessage)]
    assert [message_text(m.content) for m in human] == ["первое", "второе"]


async def test_system_prompt_does_not_pile_up(settings: Settings) -> None:
    """Системный промпт живёт в model_input, а не в истории — иначе он копился бы."""
    graph = build_graph(settings, InMemorySaver())

    for _ in range(3):
        result = await graph.ainvoke(
            {"messages": [HumanMessage(content="эй")]}, config=_config("s")
        )

    assert all(getattr(m, "type", "") != "system" for m in result["messages"])


async def test_complete_service(settings: Settings) -> None:
    graph = build_graph(settings, InMemorySaver())

    answer = await complete(graph, settings, uuid.uuid4(), "default", "привет")

    assert isinstance(answer, str)
    assert answer


async def test_stream_emits_tokens_and_done(settings: Settings) -> None:
    """Ответ приезжает несколькими токенами, поток закрывается событием done."""
    graph = build_graph(settings, InMemorySaver())

    events = [e async for e in stream(graph, settings, uuid.uuid4(), "default", "привет")]

    names = [e["event"] for e in events]
    assert names.count("token") > 1, f"ожидали несколько токенов, получили: {names}"
    assert "node" in names
    assert names[-1] == "done"


async def test_stream_does_not_leak_system_prompt(settings: Settings) -> None:
    """stream_mode='messages' отдаёт любые сообщения из нод — системный промпт
    в поток попасть не должен."""
    from app.agent.graph import SYSTEM_PROMPT

    graph = build_graph(settings, InMemorySaver())

    events = [e async for e in stream(graph, settings, uuid.uuid4(), "default", "привет")]
    body = "".join(e["data"] for e in events if e["event"] == "token")

    assert SYSTEM_PROMPT.strip().splitlines()[0] not in body
