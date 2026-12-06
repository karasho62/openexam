"""Daily LLM usage counting and atomic quota reservation against llm_usage_logs."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.config import get_settings
from app.db.models import LLMUsageLog, User

QuotaAction = Literal["grade", "generate"]

_user_quota_locks: dict[int, asyncio.Lock] = {}


def _get_user_lock(user_id: int) -> asyncio.Lock:
    lock = _user_quota_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _user_quota_locks[user_id] = lock
    return lock


def _stage_for_action(action: QuotaAction) -> str:
    return "grader" if action == "grade" else "blueprint"


def _today_utc_start() -> datetime:
    now = datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


async def count_daily_usage(
    db: AsyncSession,
    user_id: int,
    action: QuotaAction,
) -> int:
    """Count today's non-BYOK successful or in-flight (pending) LLM actions for a user."""
    stage = _stage_for_action(action)
    day_start = _today_utc_start()
    stmt = select(func.count(LLMUsageLog.id)).where(
        LLMUsageLog.user_id == user_id,
        LLMUsageLog.stage == stage,
        LLMUsageLog.is_byok.is_(False),
        LLMUsageLog.status.in_(("ok", "pending")),
        LLMUsageLog.created_at >= day_start,
    )
    result = await db.execute(stmt)
    return int(result.scalar_one() or 0)


async def get_user_quota_status(db: AsyncSession, user: User) -> dict[str, int]:
    """Return today's quota usage and limits for an authenticated user."""
    grade_used = await count_daily_usage(db, user.id, "grade")
    gen_used = await count_daily_usage(db, user.id, "generate")
    return {
        "grade_used": grade_used,
        "grade_limit": user.daily_grade_quota,
        "gen_used": gen_used,
        "gen_limit": user.daily_gen_quota,
    }


def _check_mock_byok_policy(user: User | None, byok: BYOKConfig | None) -> None:
    if byok is None or byok.provider != "mock":
        return
    cfg = get_settings()
    is_testing = os.getenv("TESTING") == "1"
    if cfg.environment.strip().lower() == "production" and not is_testing:
        if user is None or user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Mock BYOK provider is disabled for non-admin callers in production.",
            )


async def check_llm_access_and_quota(
    db: AsyncSession,
    user: User | None,
    byok: BYOKConfig | None,
    action: QuotaAction,
) -> None:
    """Enforce guest/BYOK/admin/quota rules before invoking server-funded LLMs.

    Rules:
    - BYOK requests bypass login and daily quotas (mock BYOK blocked for non-admins in production).
    - Guests without BYOK receive 401 with instructions to sign in or pass BYOK headers.
    - Admin users bypass daily quotas.
    - Regular users must stay within their daily_grade_quota or daily_gen_quota (429 if exceeded).
    """
    _check_mock_byok_policy(user, byok)
    if byok is not None:
        return

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Sign in to use server-hosted AI quota, or supply your own API key via "
                "BYOK headers (X-OpenExam-BYOK-Provider / Model / Key)."
            ),
        )

    if user.role == "admin":
        return

    used = await count_daily_usage(db, user.id, action)
    limit = user.daily_grade_quota if action == "grade" else user.daily_gen_quota
    if used >= limit:
        label = "grading" if action == "grade" else "paper generation"
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Daily {label} quota exceeded ({used}/{limit}). "
                "Supply a BYOK API key to continue without limits, or try again tomorrow."
            ),
        )


async def reserve_quota_slot(
    db: AsyncSession,
    user: User | None,
    byok: BYOKConfig | None,
    action: QuotaAction,
) -> LLMUsageLog | None:
    """Atomically verify quota and reserve a 'pending' LLMUsageLog slot before an LLM call.

    Returns the reservation LLMUsageLog row for regular non-BYOK users (which MUST be released
    via release_quota_slot in a finally block once the real usage log is recorded or on failure),
    or None for BYOK/admin callers.
    """
    _check_mock_byok_policy(user, byok)
    if byok is not None:
        return None

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Sign in to use server-hosted AI quota, or supply your own API key via "
                "BYOK headers (X-OpenExam-BYOK-Provider / Model / Key)."
            ),
        )

    if user.role == "admin":
        return None

    async with _get_user_lock(user.id):
        used = await count_daily_usage(db, user.id, action)
        limit = user.daily_grade_quota if action == "grade" else user.daily_gen_quota
        if used >= limit:
            label = "grading" if action == "grade" else "paper generation"
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Daily {label} quota exceeded ({used}/{limit}). "
                    "Supply a BYOK API key to continue without limits, or try again tomorrow."
                ),
            )

        reservation = LLMUsageLog(
            user_id=user.id,
            stage=_stage_for_action(action),
            provider_name="quota_reservation",
            model_name="pending",
            is_byok=False,
            prompt_tokens=0,
            completion_tokens=0,
            estimated_cost_usd=0.0,
            latency_ms=0,
            status="pending",
        )
        db.add(reservation)
        await db.commit()
        await db.refresh(reservation)
        return reservation


async def release_quota_slot(
    db: AsyncSession,
    reservation: LLMUsageLog | None,
) -> None:
    """Remove a temporary 'pending' quota reservation once the LLM operation completes."""
    if reservation is None:
        return
    reservation_id = reservation.id
    try:
        await db.execute(
            delete(LLMUsageLog).where(
                LLMUsageLog.id == reservation_id,
                LLMUsageLog.status == "pending",
            )
        )
        await db.commit()
    except Exception:  # noqa: BLE001
        await db.rollback()
