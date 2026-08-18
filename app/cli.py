"""CLI: обслуживание и быстрый прогон агента без HTTP и без БД.

app checkpointer-setup   # создать схему и таблицы чекпоинтера
app graph                # выгрузить схему графа в Mermaid
app chat "привет"        # прогнать агента в памяти, со стримом в консоль
"""

from __future__ import annotations

import asyncio
import uuid

import typer

from app.agent.checkpointer import ensure_schema, scoped_dsn
from app.agent.graph import build_graph
from app.settings import get_settings

cli = typer.Typer(no_args_is_help=True, add_completion=False)


@cli.command("checkpointer-setup")
def checkpointer_setup() -> None:
    """Создать схему и таблицы чекпоинтера. Идемпотентно, гоняется на каждом старте."""
    settings = get_settings()
    if settings.agent.checkpointer != "postgres":
        typer.echo("AGENT__CHECKPOINTER != postgres — нечего создавать")
        return

    ensure_schema(settings.db.dsn, settings.agent.schema_name)

    async def _setup() -> None:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        dsn = scoped_dsn(settings.db.dsn, settings.agent.schema_name)
        async with AsyncPostgresSaver.from_conn_string(dsn) as saver:
            await saver.setup()

    asyncio.run(_setup())
    typer.echo(f"чекпоинтер готов: схема {settings.agent.schema_name!r}")


@cli.command("graph")
def export_graph() -> None:
    """Показать структуру графа в Mermaid."""
    from langgraph.checkpoint.memory import InMemorySaver

    settings = get_settings()
    graph = build_graph(settings, InMemorySaver())
    typer.echo(graph.get_graph().draw_mermaid())


@cli.command("chat")
def chat(message: str, thread: str = "cli") -> None:
    """Прогнать агента и посмотреть стрим. Ни HTTP, ни PostgreSQL не нужны."""
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver

    settings = get_settings()
    graph = build_graph(settings, InMemorySaver())
    thread_id = uuid.uuid5(uuid.NAMESPACE_DNS, thread)

    async def _run() -> None:
        from app.services.chat import build_config
        from app.sse import message_text

        config = build_config(settings, thread_id, settings.default_tenant)
        async for chunk, _meta in graph.astream(
            {"messages": [HumanMessage(content=message)]},
            config=config,
            stream_mode="messages",
        ):
            # Только ответ модели: в этот режим попадают и системные сообщения.
            if isinstance(chunk, AIMessage):
                typer.echo(message_text(chunk.content), nl=False)
        typer.echo("")

    asyncio.run(_run())


if __name__ == "__main__":
    cli()
