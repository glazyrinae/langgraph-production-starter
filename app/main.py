"""Сборка приложения.

Ресурсы, которые дорого создавать, поднимаются один раз в lifespan:
пул к БД, соединение чекпоинтера, скомпилированный граф.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from app.agent.checkpointer import open_checkpointer
from app.agent.graph import build_graph
from app.api import api_router
from app.db import create_engine, create_session_factory
from app.logging import configure_logging, get_logger
from app.settings import Settings, get_settings

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings

    async with AsyncExitStack() as stack:
        engine = create_engine(settings.db)
        stack.push_async_callback(engine.dispose)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)

        checkpointer = await stack.enter_async_context(open_checkpointer(settings))
        app.state.checkpointer = checkpointer
        app.state.graph = build_graph(settings, checkpointer)

        log.info(
            "app_started",
            env=settings.env,
            llm_provider=settings.llm.provider,
            checkpointer=settings.agent.checkpointer,
        )
        yield

    log.info("app_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_logs=settings.env == "prod")

    app = FastAPI(
        title="LangGraph Production Starter",
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(api_router)
    return app


app = create_app()
