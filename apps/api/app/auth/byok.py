"""Request-scoped BYOK (Bring Your Own Key) header parser.

SECURITY INVARIANT: BYOK API keys live strictly in request memory.
They must NEVER be persisted to disk/DB and NEVER written to logs or reprs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from fastapi import HTTPException, Request, status
from sqlalchemy import select

from app.auth.security import ACCESS_COOKIE_NAME, decode_token
from app.config import get_settings
from app.db.base import get_session_factory
from app.db.models import User
from app.security_net import validate_model_name, validate_outbound_url

ALLOWED_BYOK_PROVIDERS = frozenset(
    {"openai", "anthropic", "gemini", "openai_compatible", "mock"}
)

HEADER_PROVIDER = "X-OpenExam-BYOK-Provider"
HEADER_MODEL = "X-OpenExam-BYOK-Model"
HEADER_KEY = "X-OpenExam-BYOK-Key"
HEADER_BASE_URL = "X-OpenExam-BYOK-Base-URL"


@dataclass(frozen=True, slots=True)
class BYOKConfig:
    """Memory-only per-request LLM credentials supplied via HTTP headers."""

    provider: str
    model: str
    api_key: str
    base_url: str | None = None

    def __repr__(self) -> str:
        return (
            f"BYOKConfig(provider={self.provider!r}, model={self.model!r}, "
            f"base_url={self.base_url!r}, api_key='***REDACTED***')"
        )

    def __str__(self) -> str:
        return self.__repr__()


async def _is_request_active_admin(request: Request) -> bool:
    """Check whether the incoming request carries an active admin access token."""
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        return False

    payload = decode_token(token, expected_type="access")
    if not payload or payload.get("role") != "admin":
        return False

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return False

    factory = get_session_factory()
    async with factory() as db:
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        return bool(user is not None and user.is_active and user.role == "admin")


async def get_byok_config(request: Request) -> BYOKConfig | None:
    """Parse and validate optional BYOK credentials from incoming HTTP request headers."""
    provider = (request.headers.get(HEADER_PROVIDER) or "").strip().lower()
    model = (request.headers.get(HEADER_MODEL) or "").strip()
    api_key = (request.headers.get(HEADER_KEY) or "").strip()
    base_url = (request.headers.get(HEADER_BASE_URL) or "").strip() or None

    if not provider and not model and not api_key and not base_url:
        return None

    if provider not in ALLOWED_BYOK_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid {HEADER_PROVIDER} header. Expected one of: "
                f"{', '.join(sorted(ALLOWED_BYOK_PROVIDERS))}."
            ),
        )

    if base_url is not None and provider != "openai_compatible":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"{HEADER_BASE_URL} header is only permitted when {HEADER_PROVIDER} "
                "is 'openai_compatible'."
            ),
        )

    if provider == "mock":
        cfg = get_settings()
        is_testing = os.getenv("TESTING") == "1"
        if cfg.environment.strip().lower() == "production" and not is_testing:
            if not await _is_request_active_admin(request):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Mock BYOK provider is disabled for non-admin callers in production.",
                )
        resolved_model = model or "mock-jre-v1"
        try:
            resolved_model = validate_model_name(resolved_model)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        return BYOKConfig(
            provider="mock",
            model=resolved_model,
            api_key="",
            base_url=None,
        )

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{HEADER_KEY} header is required when using BYOK provider '{provider}'.",
        )

    if not model:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{HEADER_MODEL} header is required when using BYOK provider '{provider}'.",
        )

    try:
        validated_model = validate_model_name(model)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    validated_base_url: str | None = None
    if provider == "openai_compatible":
        if not base_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{HEADER_BASE_URL} header is required for 'openai_compatible' BYOK provider.",
            )
        try:
            validated_base_url = validate_outbound_url(
                base_url, require_https=True, allow_private=False
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid {HEADER_BASE_URL}: {exc}",
            ) from exc

    return BYOKConfig(
        provider=provider,
        model=validated_model,
        api_key=api_key,
        base_url=validated_base_url,
    )
