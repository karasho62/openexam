"""Authentication and user profile router (HttpOnly cookie JWT + refresh + Guest-First)."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_optional_user
from app.auth.quota import get_user_quota_status
from app.auth.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    decode_token,
    hash_password_async,
    set_auth_cookies,
    verify_dummy_password_async,
    verify_password_async,
)
from app.config import get_settings
from app.db.base import get_db
from app.db.models import User
from app.routers.serializers import serialize_user

router = APIRouter(prefix="/auth", tags=["auth"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned) or len(cleaned) > 255:
        raise ValueError("Invalid email address format.")
    return cleaned


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email(value)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email(value)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    email = payload.email.strip().lower()

    existing = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    password_hash = await hash_password_async(payload.password)
    user = User(
        email=email,
        password_hash=password_hash,
        display_name=payload.display_name.strip(),
        role="user",
        daily_grade_quota=settings.default_user_daily_grade_quota,
        daily_gen_quota=settings.default_user_daily_gen_quota,
        is_active=True,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    await db.refresh(user)

    set_auth_cookies(response, user_id=user.id, role=user.role, settings=settings)
    return {"user": serialize_user(user)}


@router.post("/login")
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    email = payload.email.strip().lower()

    user = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()

    if user is None:
        await verify_dummy_password_async(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    password_ok = await verify_password_async(user.password_hash, payload.password)
    if not user.is_active or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    set_auth_cookies(response, user_id=user.id, role=user.role, settings=settings)
    return {"user": serialize_user(user)}


@router.post("/refresh")
async def refresh_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Validate the HttpOnly refresh cookie and rotate access + refresh cookies."""
    settings = get_settings()
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    payload = decode_token(refresh_token or "", expected_type="refresh", settings=settings)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token. Please sign in again.",
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token subject.",
        ) from exc

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account inactive or not found.",
        )

    set_auth_cookies(response, user_id=user.id, role=user.role, settings=settings)
    return {"user": serialize_user(user)}


@router.post("/logout")
async def logout(response: Response) -> dict[str, bool]:
    settings = get_settings()
    clear_auth_cookies(response, settings=settings)
    return {"ok": True}


@router.get("/me")
async def get_me(
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if user is None:
        return {"authenticated": False, "user": None, "quota": None}
    quota = await get_user_quota_status(db, user)
    return {
        "authenticated": True,
        "user": serialize_user(user),
        "quota": quota,
    }
