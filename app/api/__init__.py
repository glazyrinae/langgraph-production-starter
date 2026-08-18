"""Роутер v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import chat, health, threads

api_router = APIRouter()
api_router.include_router(health.router)

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(chat.router)
v1_router.include_router(threads.router)

api_router.include_router(v1_router)

__all__ = ["api_router"]
