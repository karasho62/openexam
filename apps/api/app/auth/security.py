"""Password hashing (Argon2id with async thread offload) and JWT HttpOnly cookie helpers."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Response

from app.config import Settings, get_settings

ACCESS_COOKIE_NAME = "openexam_access_token"
REFRESH_COOKIE_NAME = "openexam_refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"
JWT_ALGORITHM = "HS256"

_password_hasher = PasswordHasher()
# Precomputed dummy Argon2id hash for constant-time missing-user login verification.
_DUMMY_PASSWORD_HASH = _password_hasher.hash("openexam-dummy-constant-time-guard-secret")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not password_hash or not password:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


async def hash_password_async(password: str) -> str:
    """Run Argon2id password hashing off the async event loop."""
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(password_hash: str, password: str) -> bool:
    """Run Argon2id password verification off the async event loop."""
    return await asyncio.to_thread(verify_password, password_hash, password)


async def verify_dummy_password_async(password: str) -> None:
    """Burn equivalent Argon2id verification time when a login email does not exist."""
    await asyncio.to_thread(verify_password, _DUMMY_PASSWORD_HASH, password or "dummy")


def create_access_token(
    user_id: int,
    role: str,
    settings: Settings | None = None,
) -> str:
    """Issue a signed short-lived JWT access token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, cfg.secret_key, algorithm=JWT_ALGORITHM)


def create_refresh_token(
    user_id: int,
    role: str,
    settings: Settings | None = None,
) -> str:
    """Issue a signed longer-lived JWT refresh token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=cfg.refresh_token_expire_days)).timestamp()),
    }
    return jwt.encode(payload, cfg.secret_key, algorithm=JWT_ALGORITHM)


def decode_token(
    token: str,
    expected_type: str = "access",
    settings: Settings | None = None,
) -> dict[str, Any] | None:
    """Validate and decode a JWT token; returns None on any error or type mismatch."""
    if not token:
        return None
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(token, cfg.secret_key, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    if not payload.get("sub"):
        return None
    return payload


def set_auth_cookies(
    response: Response,
    user_id: int,
    role: str,
    settings: Settings | None = None,
) -> None:
    """Attach HttpOnly access and scoped refresh cookies to an HTTP response."""
    cfg = settings or get_settings()
    access_token = create_access_token(user_id=user_id, role=role, settings=cfg)
    refresh_token = create_refresh_token(user_id=user_id, role=role, settings=cfg)

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        max_age=cfg.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        max_age=cfg.refresh_token_expire_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )


def clear_auth_cookies(
    response: Response,
    settings: Settings | None = None,
) -> None:
    """Clear HttpOnly access and scoped refresh cookies."""
    cfg = settings or get_settings()
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        path="/",
    )
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        path=REFRESH_COOKIE_PATH,
    )
