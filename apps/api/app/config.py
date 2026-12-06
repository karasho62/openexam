"""Centralized typed configuration for OpenExam API."""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OpenExam API"
    app_version: str = "0.1.0"
    environment: str = "development"

    # Security
    secret_key: str = "dev-insecure-change-me-in-production-openexam-secret-key"
    encryption_key: str = ""
    access_token_expire_minutes: int = 60 * 12
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/openexam.db"

    # Bootstrap Admin
    admin_email: str = "admin@openexam.local"
    admin_password: str = "ChangeMe123!"
    admin_display_name: str = "OpenExam Admin"

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Scheduler
    scheduler_enabled: bool = True
    daily_crawl_cron: str = "0 7 * * *"
    scheduler_timezone: str = "Asia/Hong_Kong"
    default_daily_paper_count: int = 2
    default_difficulty_mode: str = "realistic"

    # Quotas
    default_user_daily_grade_quota: int = 5
    default_user_daily_gen_quota: int = 2

    # Optional pre-seeded external provider keys
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    # PDF Chromium binary override
    chromium_executable_path: str = ""

    # Crawler hygiene
    crawler_user_agent: str = "OpenExamBot/0.1 (+https://github.com/openexam; polite-rss-reader)"
    crawler_timeout_seconds: float = 12.0
    crawler_max_articles_per_source: int = 20
    crawler_fetch_fulltext: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_fernet_key(self) -> bytes:
        """Return a valid 32-byte urlsafe-base64 Fernet key.

        Uses ENCRYPTION_KEY if explicitly provided; otherwise deterministically
        derives a Fernet key from SECRET_KEY so zero-config local startups work.
        """
        if self.encryption_key.strip():
            return self.encryption_key.strip().encode("utf-8")
        digest = hashlib.sha256(self.secret_key.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)

    def ensure_sqlite_dir(self) -> None:
        if self.database_url.startswith("sqlite"):
            path_part = self.database_url.split("///", 1)[-1]
            if path_part and path_part != ":memory:":
                Path(path_part).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
