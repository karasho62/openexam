"""Shared pytest fixtures for OpenExam backend tests."""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import Settings, get_settings  # noqa: E402
from app.db.base import create_all_tables, get_engine, get_session_factory, init_engine  # noqa: E402


@pytest.fixture
async def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Create isolated per-test Settings backed by a temp SQLite database."""
    db_file = tmp_path / "test_openexam.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-openexam-unit-tests-only-123456")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@openexam.test")
    monkeypatch.setenv("ADMIN_PASSWORD", "AdminPass123!")
    monkeypatch.setenv("ADMIN_DISPLAY_NAME", "Test Admin")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    settings = get_settings()
    init_engine(settings)
    await create_all_tables()
    yield settings
    engine = get_engine()
    await engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
async def db_session(test_settings: Settings) -> AsyncGenerator[AsyncSession, None]:
    """Provide an async SQLAlchemy session on the isolated per-test SQLite DB."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


@pytest.fixture
async def api_client(test_settings: Settings) -> AsyncGenerator[httpx.AsyncClient, None]:
    """Provide an AsyncClient wired to the FastAPI app with bootstrapped DB."""
    from app.bootstrap import bootstrap_application
    from app.main import create_app

    os.environ["TESTING"] = "1"
    await bootstrap_application(settings=test_settings)
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
