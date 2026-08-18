"""Зависимости FastAPI. Всё, что берётся из запроса или из app.state, — здесь."""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.settings import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class Principal:
    """Кто пришёл. Пока арендатор всегда один, но он есть в модели данных
    с первого дня — чтобы не перестраивать индексы и thread_id задним числом."""

    tenant_id: str
    subject: str


def get_app_settings() -> Settings:
    return get_settings()


SettingsDep = Annotated[Settings, Depends(get_app_settings)]


def get_graph(request: Request) -> Any:
    """Граф компилируется один раз при старте (см. app/main.py) и живёт в app.state."""
    return request.app.state.graph


GraphDep = Annotated[Any, Depends(get_graph)]


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_principal(
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
) -> Principal:
    token_required = bool(settings.api_token)
    token_ok = credentials is not None and secrets.compare_digest(
        credentials.credentials, settings.api_token or ""
    )
    if token_required and not token_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Principal(tenant_id=settings.default_tenant, subject="anonymous")


PrincipalDep = Annotated[Principal, Depends(get_principal)]
