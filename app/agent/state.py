"""Состояние графа.

`messages` — история диалога. Reducer `add_messages` из LangGraph склеивает её
аккуратно: добавляет новые сообщения и обновляет существующие по id.
Именно это поле сохраняется чекпоинтером.

`model_input` — то, что мы фактически отправляем в модель на этом шаге
(системный промпт + обрезанное окно истории). Reducer'а нет: значение просто
перезаписывается каждый раз, поэтому системный промпт не копится в истории.
"""

from __future__ import annotations

from typing import Annotated, NotRequired, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    model_input: NotRequired[list[AnyMessage]]
