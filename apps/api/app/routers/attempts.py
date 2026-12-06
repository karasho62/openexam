"""Interactive exam attempts, AI paragraph grading, and personal dashboard analytics."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.byok import BYOKConfig, get_byok_config
from app.auth.dependencies import get_current_user, get_optional_user
from app.auth.quota import get_user_quota_status, release_quota_slot, reserve_quota_slot
from app.db.base import get_db
from app.db.models import ExamAttempt, ExamPaper, User
from app.llm.router import LLMRouter
from app.llm.types import LLMProviderError
from app.packs.registry import registry
from app.routers.papers import can_access_paper
from app.routers.serializers import serialize_attempt
from app.services.grading_service import compute_word_count, grade_essay

router = APIRouter(tags=["attempts"])


class DraftAttemptRequest(BaseModel):
    paper_id: int
    question_key: Literal["cn", "en"]
    draft_text: str = ""
    elapsed_seconds: int = Field(default=0, ge=0)


class GradeAttemptRequest(BaseModel):
    paper_id: int
    question_key: Literal["cn", "en"]
    essay_text: str = Field(min_length=1)
    elapsed_seconds: int = Field(default=0, ge=0)
    attempt_id: int | None = None


@router.get("/attempts")
async def list_attempts(
    paper_id: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    conditions = [ExamAttempt.user_id == user.id]
    if paper_id is not None:
        conditions.append(ExamAttempt.paper_id == paper_id)

    stmt = (
        select(ExamAttempt)
        .options(selectinload(ExamAttempt.paper))
        .where(*conditions)
        .order_by(ExamAttempt.updated_at.desc(), ExamAttempt.id.desc())
    )
    attempts = list((await db.execute(stmt)).scalars().all())
    return {"items": [serialize_attempt(a) for a in attempts]}


@router.post("/attempts/draft")
async def save_draft(
    payload: DraftAttemptRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    paper = (
        await db.execute(select(ExamPaper).where(ExamPaper.id == payload.paper_id))
    ).scalar_one_or_none()
    if paper is None or not can_access_paper(paper, user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam paper not found.")

    existing_stmt = (
        select(ExamAttempt)
        .where(
            ExamAttempt.user_id == user.id,
            ExamAttempt.paper_id == paper.id,
            ExamAttempt.question_key == payload.question_key,
            ExamAttempt.status == "draft",
        )
        .order_by(ExamAttempt.updated_at.desc())
        .limit(1)
    )
    attempt = (await db.execute(existing_stmt)).scalar_one_or_none()
    if attempt is None:
        attempt = ExamAttempt(
            paper_id=paper.id,
            user_id=user.id,
            question_key=payload.question_key,
            status="draft",
        )
        db.add(attempt)

    metrics: dict[str, Any] | None = None
    try:
        pack = registry.get(paper.pack_id)
        metrics = pack.compute_deterministic_essay_metrics(
            payload.question_key, payload.draft_text
        )
    except KeyError:
        metrics = None

    attempt.draft_text = payload.draft_text
    attempt.word_count = compute_word_count(payload.question_key, payload.draft_text, metrics)
    attempt.elapsed_seconds = payload.elapsed_seconds

    await db.commit()
    await db.refresh(attempt)
    return serialize_attempt(attempt, paper=paper)


@router.post("/attempts/grade")
async def grade_attempt(
    payload: GradeAttemptRequest,
    user: User | None = Depends(get_optional_user),
    byok: BYOKConfig | None = Depends(get_byok_config),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    paper = (
        await db.execute(select(ExamPaper).where(ExamPaper.id == payload.paper_id))
    ).scalar_one_or_none()
    if paper is None or not can_access_paper(paper, user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam paper not found.")

    try:
        pack = registry.get(paper.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {paper.pack_id}",
        ) from exc

    reservation = await reserve_quota_slot(db, user=user, byok=byok, action="grade")
    try:
        llm_router = LLMRouter(db)
        try:
            attempt, report, persisted = await grade_essay(
                db=db,
                pack=pack,
                llm_router=llm_router,
                paper=paper,
                question_key=payload.question_key,
                essay_text=payload.essay_text,
                elapsed_seconds=payload.elapsed_seconds,
                user=user,
                attempt_id=payload.attempt_id,
                byok=byok,
            )
        except LLMProviderError as exc:
            is_admin = user is not None and user.role == "admin"
            detail = (
                f"LLM grading failed: {exc}"
                if is_admin
                else "Upstream LLM grading request failed. Verify your provider credentials and try again."
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=detail,
            ) from exc
    finally:
        await release_quota_slot(db, reservation)

    grading_out = report.model_dump() if isinstance(report, BaseModel) else report
    return {
        "attempt": serialize_attempt(attempt, paper=paper) if attempt is not None else None,
        "grading": grading_out,
        "persisted": persisted,
    }


def _extract_attempt_tension(attempt: ExamAttempt) -> str:
    paper = attempt.paper
    if paper is None:
        return "general"
    paper_json = paper.paper_json or {}
    q_field = "chinese_question" if attempt.question_key == "cn" else "english_question"
    q_data = paper_json.get(q_field) or {}
    tension = q_data.get("tension_archetype")
    if tension:
        return str(tension)
    if paper.tension_archetypes_json:
        return str(paper.tension_archetypes_json[0])
    return "general"


@router.get("/dashboard/stats")
async def get_dashboard_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(ExamAttempt)
        .options(selectinload(ExamAttempt.paper))
        .where(ExamAttempt.user_id == user.id)
        .order_by(ExamAttempt.updated_at.desc(), ExamAttempt.id.desc())
    )
    attempts = list((await db.execute(stmt)).scalars().all())
    graded = [a for a in attempts if a.status == "graded" and a.overall_score is not None]

    avg_score = (
        round(sum(float(a.overall_score or 0.0) for a in graded) / len(graded), 2)
        if graded
        else 0.0
    )

    dim_scores: dict[str, list[float]] = defaultdict(list)
    dim_names: dict[str, str] = {}
    tension_scores: dict[str, list[float]] = defaultdict(list)
    missed_traps: dict[str, int] = defaultdict(int)

    for att in graded:
        tension = _extract_attempt_tension(att)
        tension_scores[tension].append(float(att.overall_score or 0.0))

        gjson = att.grading_json or {}
        for dim in gjson.get("rubric_dimensions") or []:
            if not isinstance(dim, dict):
                continue
            dim_id = str(dim.get("dimension_id") or dim.get("name") or "").strip()
            if not dim_id:
                continue
            dim_names[dim_id] = str(dim.get("name") or dim_id)
            try:
                dim_scores[dim_id].append(float(dim.get("score", 0.0)))
            except (TypeError, ValueError):
                continue

        for trap in gjson.get("trap_results") or []:
            if isinstance(trap, dict) and trap.get("status") in ("missed", "fell_into_trap"):
                title = str(trap.get("title") or trap.get("trap_id") or "").strip()
                if title:
                    missed_traps[title] += 1

    dimension_averages = {
        dim_id: round(sum(vals) / len(vals), 2)
        for dim_id, vals in dim_scores.items()
        if vals
    }

    tension_breakdown = [
        {
            "tension": tension,
            "count": len(scores),
            "avg_score": round(sum(scores) / len(scores), 2),
        }
        for tension, scores in sorted(tension_scores.items())
    ]

    weak_spots: list[str] = []
    for dim_id, avg_val in sorted(dimension_averages.items(), key=lambda kv: kv[1]):
        if avg_val < 7.5:
            weak_spots.append(f"{dim_names.get(dim_id, dim_id)} (avg {avg_val}/10)")
    for trap_title, count in sorted(missed_traps.items(), key=lambda kv: -kv[1])[:3]:
        weak_spots.append(f"Trap missed ({count}x): {trap_title}")

    quota = await get_user_quota_status(db, user)
    return {
        "total_attempts": len(attempts),
        "graded_attempts": len(graded),
        "average_score": avg_score,
        "dimension_averages": dimension_averages,
        "tension_breakdown": tension_breakdown,
        "recent_attempts": [serialize_attempt(a) for a in attempts[:10]],
        "weak_spots": weak_spots[:6],
        "quota": quota,
    }
