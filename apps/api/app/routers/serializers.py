"""Shared API response serializers matching docs/api-contract.md."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.db.models import (
    ExamAttempt,
    ExamPaper,
    LLMProviderConfig,
    LLMRoutingConfig,
    LLMUsageLog,
    NewsArticle,
    NewsSource,
    PipelineJob,
    PolicyCluster,
    SchedulerSettings,
    User,
)
from app.llm.crypto import mask_encrypted_key


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "daily_grade_quota": user.daily_grade_quota,
        "daily_gen_quota": user.daily_gen_quota,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def serialize_news_source(source: NewsSource) -> dict[str, Any]:
    return {
        "id": source.id,
        "pack_id": source.pack_id,
        "name": source.name,
        "url": source.url,
        "source_type": source.source_type,
        "language": source.language,
        "category": source.category,
        "is_enabled": source.is_enabled,
        "last_fetched_at": source.last_fetched_at.isoformat() if source.last_fetched_at else None,
        "last_status": source.last_status,
        "created_at": source.created_at.isoformat() if source.created_at else None,
    }


def serialize_news_article(article: NewsArticle) -> dict[str, Any]:
    return {
        "id": article.id,
        "pack_id": article.pack_id,
        "source_id": article.source_id,
        "source_name": article.source.name if article.source else "RSS",
        "title": article.title,
        "url": article.url,
        "summary": article.summary,
        "language": article.language,
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "fetched_at": article.fetched_at.isoformat() if article.fetched_at else None,
    }


async def load_articles_by_ids(
    db: AsyncSession,
    article_ids: set[int],
) -> dict[int, NewsArticle]:
    if not article_ids:
        return {}
    stmt = (
        select(NewsArticle)
        .options(selectinload(NewsArticle.source))
        .where(NewsArticle.id.in_(article_ids))
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {a.id: a for a in rows}


def serialize_policy_cluster(
    cluster: PolicyCluster,
    articles_by_id: dict[int, NewsArticle] | None = None,
) -> dict[str, Any]:
    lookup = articles_by_id or {}
    source_articles = []
    for aid in cluster.source_article_ids_json or []:
        art = lookup.get(int(aid))
        if art is not None:
            source_articles.append(
                {
                    "id": art.id,
                    "title": art.title,
                    "url": art.url,
                    "source_name": art.source.name if art.source else "RSS",
                    "published_at": art.published_at.isoformat() if art.published_at else None,
                    "language": art.language,
                }
            )
    return {
        "id": cluster.id,
        "pack_id": cluster.pack_id,
        "cluster_date": cluster.cluster_date.isoformat(),
        "title_zh": cluster.title_zh,
        "title_en": cluster.title_en,
        "tension_archetype": cluster.tension_archetype,
        "policy_summary": cluster.policy_summary,
        "stakeholders": list(cluster.stakeholders_json or []),
        "score": cluster.score,
        "status": cluster.status,
        "source_articles": source_articles,
    }


def serialize_paper_summary(paper: ExamPaper) -> dict[str, Any]:
    report = paper.verification_report_json or {}
    checks = report.get("checks") or []
    return {
        "id": paper.id,
        "pack_id": paper.pack_id,
        "paper_code": paper.paper_code,
        "title_zh": paper.title_zh,
        "title_en": paper.title_en,
        "difficulty_mode": paper.difficulty_mode,
        "tension_archetypes": list(paper.tension_archetypes_json or []),
        "source_cluster_id": paper.source_cluster_id,
        "verification_passed": bool(report.get("passed", False)),
        "verification_checks_count": len(checks),
        "is_published": paper.is_published,
        "created_at": paper.created_at.isoformat() if paper.created_at else None,
    }


async def serialize_paper_detail(db: AsyncSession, paper: ExamPaper) -> dict[str, Any]:
    base = serialize_paper_summary(paper)
    source_cluster_out: dict[str, Any] | None = None
    if paper.source_cluster_id is not None:
        c_res = await db.execute(
            select(PolicyCluster).where(PolicyCluster.id == paper.source_cluster_id)
        )
        cluster = c_res.scalar_one_or_none()
        if cluster is not None:
            ids = {int(i) for i in (cluster.source_article_ids_json or [])}
            art_map = await load_articles_by_ids(db, ids)
            source_cluster_out = serialize_policy_cluster(cluster, art_map)

    return {
        **base,
        "paper_json": paper.paper_json,
        "answer_key_json": paper.answer_key_json,
        "verification_report_json": paper.verification_report_json,
        "source_cluster": source_cluster_out,
    }


def serialize_attempt(
    attempt: ExamAttempt,
    paper: ExamPaper | None = None,
) -> dict[str, Any]:
    p = paper or (attempt.__dict__.get("paper"))
    return {
        "id": attempt.id,
        "paper_id": attempt.paper_id,
        "paper_code": p.paper_code if p is not None else None,
        "paper_title_zh": p.title_zh if p is not None else None,
        "paper_title_en": p.title_en if p is not None else None,
        "user_id": attempt.user_id,
        "question_key": attempt.question_key,
        "draft_text": attempt.draft_text,
        "word_count": attempt.word_count,
        "elapsed_seconds": attempt.elapsed_seconds,
        "status": attempt.status,
        "grading_json": attempt.grading_json,
        "overall_score": attempt.overall_score,
        "created_at": attempt.created_at.isoformat() if attempt.created_at else None,
        "updated_at": attempt.updated_at.isoformat() if attempt.updated_at else None,
    }


def serialize_pipeline_job(job: PipelineJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "job_type": job.job_type,
        "pack_id": job.pack_id,
        "status": job.status,
        "progress_json": job.progress_json or {},
        "result_paper_ids": list(job.result_paper_ids_json or []),
        "error_message": job.error_message,
        "triggered_by": job.triggered_by,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


def serialize_scheduler_settings(row: SchedulerSettings) -> dict[str, Any]:
    return {
        "id": row.id,
        "pack_id": row.pack_id,
        "enabled": row.enabled,
        "cron_expr": row.cron_expr,
        "timezone": row.timezone,
        "daily_paper_count": row.daily_paper_count,
        "default_mode": row.default_mode,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def serialize_llm_provider(
    provider: LLMProviderConfig,
    settings: Settings | None = None,
) -> dict[str, Any]:
    return {
        "id": provider.id,
        "name": provider.name,
        "provider_type": provider.provider_type,
        "base_url": provider.base_url,
        "has_api_key": bool(provider.api_key_encrypted),
        "api_key_masked": mask_encrypted_key(provider.api_key_encrypted, settings=settings),
        "models": list(provider.models_json or []),
        "is_enabled": provider.is_enabled,
        "created_at": provider.created_at.isoformat() if provider.created_at else None,
        "updated_at": provider.updated_at.isoformat() if provider.updated_at else None,
    }


def serialize_llm_routing(route: LLMRoutingConfig) -> dict[str, Any]:
    return {
        "id": route.id,
        "stage": route.stage,
        "provider_id": route.provider_id,
        "provider_name": route.provider.name if route.provider else "",
        "provider_type": route.provider.provider_type if route.provider else "",
        "model_name": route.model_name,
        "temperature": route.temperature,
        "max_tokens": route.max_tokens,
        "updated_at": route.updated_at.isoformat() if route.updated_at else None,
    }


def serialize_usage_log(log: LLMUsageLog) -> dict[str, Any]:
    return {
        "id": log.id,
        "user_id": log.user_id,
        "job_id": log.job_id,
        "stage": log.stage,
        "provider_name": log.provider_name,
        "model_name": log.model_name,
        "is_byok": log.is_byok,
        "prompt_tokens": log.prompt_tokens,
        "completion_tokens": log.completion_tokens,
        "estimated_cost_usd": log.estimated_cost_usd,
        "latency_ms": log.latency_ms,
        "status": log.status,
        "error_message": log.error_message,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }
