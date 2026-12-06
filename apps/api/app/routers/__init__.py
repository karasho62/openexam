"""Aggregate v1 API router for OpenExam."""

from fastapi import APIRouter

from app.routers import admin, attempts, auth, health, packs, papers, radar

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(packs.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(radar.router)
api_v1_router.include_router(papers.router)
api_v1_router.include_router(attempts.router)
api_v1_router.include_router(admin.router)

__all__ = ["api_v1_router"]
