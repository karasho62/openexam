"""FastAPI application entrypoint and lifecycle management for OpenExam API."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.bootstrap import bootstrap_application
from app.config import get_settings
from app.db.base import get_engine, get_session_factory, init_engine
from app.pipeline.scheduler import scheduler_manager
from app.routers import api_v1_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.validate_production_security()
    init_engine(settings)
    await bootstrap_application(settings=settings)

    is_testing = os.getenv("TESTING") == "1"
    if not is_testing and settings.scheduler_enabled:
        scheduler_manager.start()
        factory = get_session_factory()
        async with factory() as db:
            await scheduler_manager.sync_from_db(db)

    try:
        yield
    finally:
        if scheduler_manager.is_running:
            scheduler_manager.shutdown()
        if not is_testing:
            await get_engine().dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    if "*" in settings.cors_origin_list:
        raise RuntimeError(
            "Wildcard '*' in CORS_ORIGINS is forbidden when allow_credentials=True."
        )
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(api_v1_router)
    return application


app = create_app()
