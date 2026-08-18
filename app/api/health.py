"""Две разные проверки: жив процесс и готов принимать трафик."""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.deps import SessionDep
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthOut)
async def liveness() -> HealthOut:
    """Процесс жив. Зависимости не проверяются — иначе рестарт-луп при лежащей БД."""
    return HealthOut(status="ok")


@router.get("/readyz", response_model=HealthOut)
async def readiness(session: SessionDep, response: Response) -> HealthOut:
    """Готов обслуживать: проверяем БД."""
    checks: dict[str, str] = {}
    try:
        await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    ok = all(v == "ok" for v in checks.values())
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthOut(status="ok" if ok else "degraded", checks=checks)
