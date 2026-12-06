"""Daily LLM usage counting and quota enforcement against llm_usage_logs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.db.models import LLMUsageLog, User

QuotaAction = Literal["grade", "generate"]


def _today_utc_start() -> datetime:
    now = datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


async def count_daily_usage(
    db: AsyncSession,
    user_id: int,
    action: QuotaAction,
) -> int:
    """Count today's non-BYOK successful LLM actions for a user."""
    stage = "grader" if action == "grade" else "blueprint"
    day_start = _today_utc_start()
    stmt = select(func.count(LLMUsageLog.id)).where(
        LLMUsageLog.user_id == user_id,
        LLMUsageLog.stage == stage,
        LLMUsageLog.is_byok.is_(False),
        LLMUsageLog.status == "ok",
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


async def check_llm_access_and_quota(
    db: AsyncSession,
    user: User | None,
    byok: BYOKConfig | None,
    action: QuotaAction,
) -> None:
    """Enforce guest/BYOK/admin/quota rules before invoking server-funded LLMs.

    Rules:
    - BYOK requests bypass login and daily quotas.
    - Guests without BYOK receive 401 with instructions to sign in or pass BYOK headers.
    - Admin users bypass daily quotas.
    - Regular users must stay within their daily_grade_quota or daily_gen_quota (429 if exceeded).
    """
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
