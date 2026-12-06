"""Exam Papers public library, detail, PDF export, and on-demand generation router."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig, get_byok_config
from app.auth.dependencies import get_optional_user
from app.auth.quota import check_llm_access_and_quota
from app.config import get_settings
from app.db.base import get_db
from app.db.models import ExamPaper, PipelineJob, PolicyCluster, User, utcnow
from app.llm.router import LLMRouter
from app.llm.types import LLMProviderError
from app.packs.registry import registry
from app.pipeline.orchestrator import PaperVerificationError, generate_single_paper
from app.routers.serializers import serialize_paper_detail, serialize_paper_summary

router = APIRouter(prefix="/papers", tags=["papers"])


class GeneratePaperRequest(BaseModel):
    pack_id: str = "hk-jre"
    difficulty_mode: Literal["realistic", "foundation"] = "realistic"
    cluster_id: int | None = None
    custom_topic: str | None = Field(default=None, max_length=300)
    custom_context: str | None = Field(default=None, max_length=4000)


@router.get("")
async def list_papers(
    pack_id: str = Query(default="hk-jre"),
    mode: str | None = Query(default=None),
    tension: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    conditions = [ExamPaper.pack_id == pack_id, ExamPaper.is_published.is_(True)]

    if mode and mode.strip():
        conditions.append(ExamPaper.difficulty_mode == mode.strip())

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        conditions.append(
            or_(
                ExamPaper.paper_code.ilike(pattern),
                ExamPaper.title_zh.ilike(pattern),
                ExamPaper.title_en.ilike(pattern),
            )
        )

    if tension and tension.strip():
        t_clean = tension.strip()
        conditions.append(cast(ExamPaper.tension_archetypes_json, String).ilike(f'%"{t_clean}"%'))

    stmt = select(ExamPaper).where(*conditions).order_by(ExamPaper.created_at.desc(), ExamPaper.id.desc())
    all_rows = list((await db.execute(stmt)).scalars().all())

    # Exact JSON membership check for tension to guarantee precision across SQLite/Postgres
    if tension and tension.strip():
        t_clean = tension.strip()
        all_rows = [p for p in all_rows if t_clean in (p.tension_archetypes_json or [])]

    total = len(all_rows)
    page_rows = all_rows[offset : offset + limit]
    return {
        "items": [serialize_paper_summary(p) for p in page_rows],
        "total": total,
    }


@router.get("/{paper_id}")
async def get_paper(
    paper_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    paper = (
        await db.execute(select(ExamPaper).where(ExamPaper.id == paper_id))
    ).scalar_one_or_none()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam paper not found.")
    return await serialize_paper_detail(db, paper)


@router.get("/{paper_id}/pdf")
async def export_paper_pdf(
    paper_id: int,
    include_answers: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> Response:
    paper = (
        await db.execute(select(ExamPaper).where(ExamPaper.id == paper_id))
    ).scalar_one_or_none()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam paper not found.")

    try:
        pack = registry.get(paper.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {paper.pack_id}",
        ) from exc

    html = pack.render_pdf_html(
        paper_code=paper.paper_code,
        paper_json=paper.paper_json,
        answer_key_json=paper.answer_key_json,
        verification_report=paper.verification_report_json,
        include_answers=include_answers,
    )

    from app.services.pdf_exporter import html_to_pdf_bytes

    settings = get_settings()
    try:
        pdf_bytes = await html_to_pdf_bytes(html, settings.chromium_executable_path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"PDF rendering unavailable: {str(exc)[:200]}",
        ) from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{paper.paper_code}.pdf"',
        },
    )


@router.post("/generate", status_code=status.HTTP_201_CREATED)
async def generate_paper(
    payload: GeneratePaperRequest,
    user: User | None = Depends(get_optional_user),
    byok: BYOKConfig | None = Depends(get_byok_config),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await check_llm_access_and_quota(db, user=user, byok=byok, action="generate")

    try:
        pack = registry.get(payload.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {payload.pack_id}",
        ) from exc

    cluster: PolicyCluster | None = None
    if payload.cluster_id is not None:
        cluster = (
            await db.execute(
                select(PolicyCluster).where(PolicyCluster.id == payload.cluster_id)
            )
        ).scalar_one_or_none()
        if cluster is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Policy cluster not found.",
            )

    job = PipelineJob(
        job_type="manual_generate",
        pack_id=payload.pack_id,
        status="running",
        progress_json={
            "phase": "generating",
            "difficulty_mode": payload.difficulty_mode,
            "is_byok": byok is not None,
        },
        result_paper_ids_json=[],
        triggered_by=user.id if user is not None else None,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    llm_router = LLMRouter(db)
    try:
        paper = await generate_single_paper(
            db=db,
            pack=pack,
            llm_router=llm_router,
            difficulty_mode=payload.difficulty_mode,
            cluster=cluster,
            custom_topic=payload.custom_topic,
            custom_context=payload.custom_context,
            byok=byok,
            user_id=user.id if user is not None else None,
            job_id=job.id,
        )
        job.status = "completed"
        job.result_paper_ids_json = [paper.id]
        job.progress_json = {**job.progress_json, "phase": "completed"}
        job.finished_at = utcnow()
        await db.commit()
    except PaperVerificationError as exc:
        job.status = "failed"
        job.error_message = str(exc)[:1000]
        job.finished_at = utcnow()
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except LLMProviderError as exc:
        job.status = "failed"
        job.error_message = str(exc)[:1000]
        job.finished_at = utcnow()
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM provider error: {exc}",
        ) from exc

    return {
        "paper": await serialize_paper_detail(db, paper),
        "job_id": job.id,
    }
