"""Формат событий SSE.

Четыре типа, больше пока не нужно:

    event: node   data: {"node": "respond"}          — граф перешёл к ноде
    event: token  data: {"text": "прив"}             — кусок ответа модели
    event: error  data: {"message": "..."}           — что-то упало
    event: done   data: {"thread_id": "..."}         — поток завершён

Heartbeat (`: ping`) и обрыв соединения клиентом берёт на себя
`EventSourceResponse` из sse-starlette.
"""

from __future__ import annotations

import json
from typing import Any


def _event(name: str, payload: dict[str, Any]) -> dict[str, str]:
    return {"event": name, "data": json.dumps(payload, ensure_ascii=False)}


def node_event(node: str) -> dict[str, str]:
    return _event("node", {"node": node})


def token_event(text: str) -> dict[str, str]:
    return _event("token", {"text": text})


def error_event(message: str) -> dict[str, str]:
    return _event("error", {"message": message})


def done_event(thread_id: str) -> dict[str, str]:
    return _event("done", {"thread_id": thread_id})


def message_text(content: Any) -> str:
    """Приводит content сообщения к строке.

    Anthropic возвращает список блоков (`[{"type": "text", "text": ...}, ...]`),
    фейковая модель — обычную строку. Нормализуем оба случая.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return ""
