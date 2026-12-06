"""ExamPack discovery router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.packs.registry import registry

router = APIRouter(tags=["packs"])


@router.get("/packs")
async def list_packs() -> list[dict[str, Any]]:
    return [meta.model_dump() for meta in registry.list_packs()]
