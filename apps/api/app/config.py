"""Centralized typed configuration and production security validation for OpenExam API."""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SECRET_KEY = "dev-insecure-change-me-in-production-openexam-secret-key"
_DEFAULT_ADMIN_PASSWORD = "ChangeMe123!"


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
    secret_key: str = _DEFAULT_SECRET_KEY
    encryption_key: str = ""
    access_token_expire_minutes: int = 60 * 12
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/openexam.db"

    # Bootstrap Admin & Showcase Seeding
    admin_email: str = "admin@openexam.local"
    admin_password: str = _DEFAULT_ADMIN_PASSWORD
    admin_display_name: str = "OpenExam Admin"
    # None = auto (True when no real .env LLM key is configured, False when a real key is set)
    seed_initial_showcase: bool | None = None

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
    crawler_user_agent: str = (
        "OpenExamBot/0.1 (+https://github.com/karasho62/openexam; polite-rss-reader)"
    )
    crawler_timeout_seconds: float = 12.0
    crawler_max_articles_per_source: int = 20
    crawler_fetch_fulltext: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_real_llm_key(self) -> bool:
        return bool(
            self.openai_api_key.strip()
            or self.anthropic_api_key.strip()
            or self.gemini_api_key.strip()
        )

    @property
    def should_seed_initial_showcase(self) -> bool:
        if self.seed_initial_showcase is not None:
            return self.seed_initial_showcase
        return not self.has_real_llm_key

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

    def validate_production_security(self) -> None:
        """Fail fast on insecure CORS or production secret/cookie/Fernet configuration."""
        if "*" in self.cors_origin_list:
            raise RuntimeError(
                "Wildcard '*' in CORS_ORIGINS is forbidden when allow_credentials=True."
            )

        if self.environment.strip().lower() != "production":
            return

        errors: list[str] = []
        if not self.secret_key.strip() or self.secret_key == _DEFAULT_SECRET_KEY or len(self.secret_key.strip()) < 32:
            errors.append(
                "SECRET_KEY must be set to a strong non-default value (>= 32 chars) in production"
            )
        if not self.admin_password.strip() or self.admin_password == _DEFAULT_ADMIN_PASSWORD or len(self.admin_password) < 8:
            errors.append(
                "ADMIN_PASSWORD must be changed from the default password in production"
            )
        enc_key = self.encryption_key.strip()
        if not enc_key:
            errors.append("ENCRYPTION_KEY must be explicitly configured as a valid Fernet key in production")
        else:
            try:
                Fernet(enc_key.encode("utf-8"))
            except (ValueError, TypeError):
                errors.append("ENCRYPTION_KEY is not a valid 32-byte urlsafe-base64 Fernet key")
        if not self.cookie_secure:
            errors.append("COOKIE_SECURE must be true in production")

        if errors:
            raise RuntimeError("Production security validation failed: " + "; ".join(errors))

    def ensure_sqlite_dir(self) -> None:
        if self.database_url.startswith("sqlite"):
            path_part = self.database_url.split("///", 1)[-1]
            if path_part and path_part != ":memory:":
                Path(path_part).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
