"""Health check router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.config import get_settings
from app.packs.registry import registry
from app.pipeline.scheduler import scheduler_manager

router = APIRouter(tags=["health"])


@router.get("/health")
async def get_health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": settings.app_version,
        "scheduler_running": scheduler_manager.is_running,
        "active_packs": registry.list_ids(),
    }
