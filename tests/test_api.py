"""HTTP-слой.

`/healthz` не трогает зависимости, поэтому проверяется без БД.
Всё остальное помечено `integration` и требует поднятого PostgreSQL:

    make up && make test-integration
"""

from __future__ import annotations

import json

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.settings import Settings


async def test_healthz_without_dependencies(settings: Settings) -> None:
    app = create_app(settings)
    # ASGITransport не запускает lifespan — значит ни БД, ни графа не нужно.
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.integration
async def test_chat_roundtrip() -> None:
    from httpx import AsyncClient as Client

    async with Client(base_url="http://localhost:8000", timeout=30) as client:
        created = await client.post("/v1/chat", json={"message": "привет"})
        assert created.status_code == 200
        thread_id = created.json()["thread_id"]
        assert created.json()["content"]

        history = await client.get(f"/v1/threads/{thread_id}")
        assert history.status_code == 200
        assert len(history.json()["messages"]) >= 2


@pytest.mark.integration
async def test_chat_stream() -> None:
    from httpx import AsyncClient as Client

    tokens: list[str] = []
    async with (
        Client(base_url="http://localhost:8000", timeout=30) as client,
        client.stream("POST", "/v1/chat/stream", json={"message": "привет"}) as response,
    ):
        assert response.status_code == 200
        async for line in response.aiter_lines():
            if line.startswith("data:"):
                payload = json.loads(line[5:].strip())
                if "text" in payload:
                    tokens.append(payload["text"])

    assert len(tokens) > 1
