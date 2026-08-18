"""Граф целиком: две ноды, рёбра, компиляция.

    START → prepare → respond → END

`prepare`  — собирает вход для модели: системный промпт + окно истории.
`respond`  — вызывает модель и кладёт ответ в историю.

Когда нод станет больше пяти — вынести их в `app/agent/nodes/`.
Пока держим в одном файле: так весь агент виден целиком.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.agent.state import AgentState
from app.llm import get_chat_model
from app.settings import Settings

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / "system.md").read_text(encoding="utf-8")


def build_graph(settings: Settings, checkpointer: BaseCheckpointSaver) -> Any:
    async def prepare(state: AgentState) -> dict[str, Any]:
        window = state["messages"][-settings.agent.history_limit :]
        return {"model_input": [SystemMessage(content=SYSTEM_PROMPT), *window]}

    async def respond(state: AgentState) -> dict[str, Any]:
        # Токены наружу отдаёт сам LangGraph через stream_mode="messages";
        # ноде для этого ничего делать не нужно.
        model = get_chat_model(settings.llm)
        answer = await model.ainvoke(state["model_input"])
        return {"messages": [answer]}

    builder = StateGraph(AgentState)
    builder.add_node("prepare", prepare)
    builder.add_node("respond", respond)
    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer)
