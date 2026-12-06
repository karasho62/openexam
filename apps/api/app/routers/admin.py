"""RBAC Admin Console router (News Sources, Scheduler, Daily Pipeline, LLM Config, Users)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.dependencies import require_admin
from app.config import get_settings
from app.crawler.clusterer import cluster_recent_articles
from app.crawler.fetcher import crawl_pack_sources
from app.db.base import get_db
from app.db.models import (
    LLMProviderConfig,
    LLMRoutingConfig,
    LLMUsageLog,
    NewsSource,
    PipelineJob,
    SchedulerSettings,
    User,
    utcnow,
)
from app.llm.crypto import decrypt_secret, encrypt_secret
from app.llm.providers import build_provider
from app.llm.router import LLMRouter
from app.llm.types import VALID_STAGES, LLMProviderError
from app.packs.registry import registry
from app.pipeline.orchestrator import PaperVerificationError, run_daily_batch
from app.pipeline.scheduler import scheduler_manager, validate_cron_expr
from app.routers.serializers import (
    serialize_llm_provider,
    serialize_llm_routing,
    serialize_news_source,
    serialize_paper_summary,
    serialize_pipeline_job,
    serialize_scheduler_settings,
    serialize_usage_log,
    serialize_user,
)
from app.security_net import validate_model_name, validate_outbound_url

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class CreateNewsSourceRequest(BaseModel):
    pack_id: str = "hk-jre"
    name: str = Field(min_length=1, max_length=160)
    url: str = Field(min_length=5, max_length=1000)
    source_type: str = "rss"
    language: str = "zh-HK"
    category: str = "media"
    is_enabled: bool = True


class UpdateNewsSourceRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    url: str | None = Field(default=None, min_length=5, max_length=1000)
    source_type: str | None = None
    language: str | None = None
    category: str | None = None
    is_enabled: bool | None = None


class RunCrawlRequest(BaseModel):
    pack_id: str = "hk-jre"
    cluster: bool = True


class UpdateSchedulerRequest(BaseModel):
    pack_id: str = "hk-jre"
    enabled: bool = True
    cron_expr: str = "0 7 * * *"
    timezone: str = "Asia/Hong_Kong"
    daily_paper_count: int = Field(default=2, ge=1, le=10)
    default_mode: Literal["realistic", "foundation"] = "realistic"


class RunDailyPipelineRequest(BaseModel):
    pack_id: str = "hk-jre"
    paper_count: int | None = Field(default=None, ge=1, le=10)
    difficulty_mode: Literal["realistic", "foundation"] | None = None
    run_crawl: bool = True


class CreateLLMProviderRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider_type: Literal["openai", "anthropic", "gemini", "openai_compatible", "mock"]
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = None
    models: list[str] = Field(default_factory=list)
    is_enabled: bool = True


class UpdateLLMProviderRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider_type: Literal["openai", "anthropic", "gemini", "openai_compatible", "mock"] | None = None
    base_url: str | None = Field(default=None, max_length=500)
    api_key: str | None = None
    models: list[str] | None = None
    is_enabled: bool | None = None


class TestLLMProviderRequest(BaseModel):
    model_name: str | None = None


class RouteItemRequest(BaseModel):
    stage: str
    provider_id: int
    model_name: str = Field(min_length=1, max_length=160)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=64, le=128000)


class UpdateRoutingRequest(BaseModel):
    routes: list[RouteItemRequest]


class UpdateUserRequest(BaseModel):
    role: Literal["user", "admin"] | None = None
    daily_grade_quota: int | None = Field(default=None, ge=0, le=10000)
    daily_gen_quota: int | None = Field(default=None, ge=0, le=10000)
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# News Sources & Crawl
# ---------------------------------------------------------------------------


def _validate_source_url_or_400(raw_url: str) -> str:
    try:
        return validate_outbound_url(raw_url, require_https=False, allow_private=False)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid news source URL: {exc}",
        ) from exc


@router.get("/sources")
async def list_sources(
    pack_id: str = Query(default="hk-jre"),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(NewsSource)
        .where(NewsSource.pack_id == pack_id)
        .order_by(NewsSource.id.asc())
    )
    sources = list((await db.execute(stmt)).scalars().all())
    return {"items": [serialize_news_source(s) for s in sources]}


@router.post("/sources", status_code=status.HTTP_201_CREATED)
async def create_source(
    payload: CreateNewsSourceRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    safe_url = _validate_source_url_or_400(payload.url)
    source = NewsSource(
        pack_id=payload.pack_id,
        name=payload.name.strip(),
        url=safe_url,
        source_type=payload.source_type,
        language=payload.language,
        category=payload.category,
        is_enabled=payload.is_enabled,
    )
    db.add(source)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A news source with this URL already exists for this pack.",
        ) from exc
    await db.refresh(source)
    return serialize_news_source(source)


@router.patch("/sources/{source_id}")
async def update_source(
    source_id: int,
    payload: UpdateNewsSourceRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    source = (
        await db.execute(select(NewsSource).where(NewsSource.id == source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="News source not found.")

    if payload.name is not None:
        source.name = payload.name.strip()
    if payload.url is not None:
        source.url = _validate_source_url_or_400(payload.url)
    if payload.source_type is not None:
        source.source_type = payload.source_type
    if payload.language is not None:
        source.language = payload.language
    if payload.category is not None:
        source.category = payload.category
    if payload.is_enabled is not None:
        source.is_enabled = payload.is_enabled

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another news source already uses this URL for this pack.",
        ) from exc
    await db.refresh(source)
    return serialize_news_source(source)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
) -> Response:
    source = (
        await db.execute(select(NewsSource).where(NewsSource.id == source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="News source not found.")
    await db.delete(source)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/crawl/run")
async def trigger_crawl(
    payload: RunCrawlRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        pack = registry.get(payload.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {payload.pack_id}",
        ) from exc

    job = PipelineJob(
        job_type="daily_crawl",
        pack_id=payload.pack_id,
        status="running",
        progress_json={"phase": "crawling", "cluster": payload.cluster},
        result_paper_ids_json=[],
        triggered_by=admin.id,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    job_id = job.id

    try:
        crawl_res = await crawl_pack_sources(db, pack_id=payload.pack_id)
        fetched = int(crawl_res.get("fetched_articles", 0))
        created_clusters = 0
        if payload.cluster:
            llm_router = LLMRouter(db)
            clusters = await cluster_recent_articles(
                db=db,
                pack=pack,
                llm_router=llm_router,
                user_id=admin.id,
                job_id=job_id,
            )
            created_clusters = len(clusters)

        job = (
            await db.execute(select(PipelineJob).where(PipelineJob.id == job_id))
        ).scalar_one()
        job.status = "succeeded"
        job.progress_json = {
            "phase": "succeeded",
            "fetched_articles": fetched,
            "created_clusters": created_clusters,
            "sources_checked": crawl_res.get("sources_checked", 0),
            "errors": crawl_res.get("errors", []),
        }
        job.finished_at = utcnow()
        await db.commit()
        await db.refresh(job)
        return {
            "job": serialize_pipeline_job(job),
            "fetched_articles": fetched,
            "created_clusters": created_clusters,
        }
    except Exception as exc:  # noqa: BLE001
        await db.rollback()
        failed_job = (
            await db.execute(select(PipelineJob).where(PipelineJob.id == job_id))
        ).scalar_one_or_none()
        if failed_job is not None:
            failed_job.status = "failed"
            failed_job.error_message = str(exc)[:1000]
            failed_job.finished_at = utcnow()
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Crawl pipeline failed: {str(exc)[:200]}",
        ) from exc


# ---------------------------------------------------------------------------
# Daily Scheduler & Batch Auto-Generation
# ---------------------------------------------------------------------------


@router.get("/scheduler")
async def get_scheduler(
    pack_id: str = Query(default="hk-jre"),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        registry.get(pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {pack_id}",
        ) from exc

    row = (
        await db.execute(
            select(SchedulerSettings).where(SchedulerSettings.pack_id == pack_id)
        )
    ).scalar_one_or_none()
    if row is None:
        settings = get_settings()
        return {
            "id": None,
            "pack_id": pack_id,
            "enabled": settings.scheduler_enabled,
            "cron_expr": settings.daily_crawl_cron,
            "timezone": settings.scheduler_timezone,
            "daily_paper_count": settings.default_daily_paper_count,
            "default_mode": settings.default_difficulty_mode,
            "updated_at": None,
        }
    return serialize_scheduler_settings(row)


@router.put("/scheduler")
async def update_scheduler(
    payload: UpdateSchedulerRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        registry.get(payload.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {payload.pack_id}",
        ) from exc

    try:
        validate_cron_expr(payload.cron_expr, payload.timezone)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    row = (
        await db.execute(
            select(SchedulerSettings).where(SchedulerSettings.pack_id == payload.pack_id)
        )
    ).scalar_one_or_none()
    if row is None:
        row = SchedulerSettings(pack_id=payload.pack_id)
        db.add(row)

    row.enabled = payload.enabled
    row.cron_expr = payload.cron_expr.strip()
    row.timezone = payload.timezone.strip()
    row.daily_paper_count = payload.daily_paper_count
    row.default_mode = payload.default_mode

    await db.commit()
    await db.refresh(row)

    scheduler_manager.reschedule_pack(row)
    return serialize_scheduler_settings(row)


@router.post("/pipeline/run-daily")
async def trigger_daily_pipeline(
    payload: RunDailyPipelineRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    try:
        pack = registry.get(payload.pack_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown exam pack: {payload.pack_id}",
        ) from exc

    llm_router = LLMRouter(db)
    try:
        job, generated = await run_daily_batch(
            db=db,
            pack=pack,
            llm_router=llm_router,
            paper_count=payload.paper_count,
            difficulty_mode=payload.difficulty_mode,
            run_crawl=payload.run_crawl,
            triggered_by=admin.id,
        )
    except PaperVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except LLMProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM provider error: {exc}",
        ) from exc

    return {
        "job": serialize_pipeline_job(job),
        "generated_papers": [serialize_paper_summary(p) for p in generated],
    }


@router.get("/jobs")
async def list_jobs(
    limit: int = Query(default=30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(PipelineJob).order_by(PipelineJob.started_at.desc(), PipelineJob.id.desc()).limit(limit)
    jobs = list((await db.execute(stmt)).scalars().all())
    return {"items": [serialize_pipeline_job(j) for j in jobs]}


# ---------------------------------------------------------------------------
# LLM Providers, Stage Routing & Usage Ledger
# ---------------------------------------------------------------------------


@router.get("/llm/providers")
async def list_llm_providers(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    providers = list(
        (await db.execute(select(LLMProviderConfig).order_by(LLMProviderConfig.id.asc())))
        .scalars()
        .all()
    )
    return {"items": [serialize_llm_provider(p, settings=settings) for p in providers]}


@router.post("/llm/providers", status_code=status.HTTP_201_CREATED)
async def create_llm_provider(
    payload: CreateLLMProviderRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    encrypted_key = (
        encrypt_secret(payload.api_key.strip(), settings=settings)
        if payload.api_key and payload.api_key.strip()
        else None
    )
    provider = LLMProviderConfig(
        name=payload.name.strip(),
        provider_type=payload.provider_type,
        base_url=payload.base_url.strip() if payload.base_url else None,
        api_key_encrypted=encrypted_key,
        models_json=[m.strip() for m in payload.models if m.strip()],
        is_enabled=payload.is_enabled,
    )
    db.add(provider)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An LLM provider with this name already exists.",
        ) from exc
    await db.refresh(provider)
    return serialize_llm_provider(provider, settings=settings)


@router.patch("/llm/providers/{provider_id}")
async def update_llm_provider(
    provider_id: int,
    payload: UpdateLLMProviderRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    provider = (
        await db.execute(select(LLMProviderConfig).where(LLMProviderConfig.id == provider_id))
    ).scalar_one_or_none()
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="LLM provider not found."
        )

    if payload.name is not None:
        provider.name = payload.name.strip()
    if payload.provider_type is not None:
        provider.provider_type = payload.provider_type
    if payload.base_url is not None:
        provider.base_url = payload.base_url.strip() or None
    if payload.api_key is not None and payload.api_key.strip():
        provider.api_key_encrypted = encrypt_secret(payload.api_key.strip(), settings=settings)
    if payload.models is not None:
        provider.models_json = [m.strip() for m in payload.models if m.strip()]
    if payload.is_enabled is not None:
        provider.is_enabled = payload.is_enabled

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another LLM provider already uses this name.",
        ) from exc
    await db.refresh(provider)
    return serialize_llm_provider(provider, settings=settings)


@router.delete("/llm/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_llm_provider(
    provider_id: int,
    db: AsyncSession = Depends(get_db),
) -> Response:
    provider = (
        await db.execute(select(LLMProviderConfig).where(LLMProviderConfig.id == provider_id))
    ).scalar_one_or_none()
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="LLM provider not found."
        )
    await db.delete(provider)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/llm/providers/{provider_id}/test")
async def test_llm_provider(
    provider_id: int,
    payload: TestLLMProviderRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    cfg = (
        await db.execute(select(LLMProviderConfig).where(LLMProviderConfig.id == provider_id))
    ).scalar_one_or_none()
    if cfg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="LLM provider not found."
        )

    api_key = ""
    if cfg.api_key_encrypted:
        try:
            api_key = decrypt_secret(cfg.api_key_encrypted, settings=settings)
        except (InvalidToken, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    f"Failed to decrypt stored API key for provider '{cfg.name}'. "
                    "Verify ENCRYPTION_KEY / SECRET_KEY configuration or re-save the key."
                ),
            ) from exc

    model_name = (
        (payload.model_name if payload and payload.model_name else None)
        or (cfg.models_json[0] if cfg.models_json else "mock-jre-v1")
    )
    try:
        model_name = validate_model_name(model_name)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    try:
        adapter = build_provider(
            provider_type=cfg.provider_type,
            api_key=api_key,
            base_url=cfg.base_url,
            provider_name=cfg.name,
        )
        ok, latency_ms, message = await adapter.test_connection(model_name)
    except LLMProviderError as exc:
        ok, latency_ms, message = False, 0, str(exc)

    return {"ok": ok, "latency_ms": latency_ms, "message": message}


@router.get("/llm/routing")
async def get_llm_routing(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = (
        select(LLMRoutingConfig)
        .options(selectinload(LLMRoutingConfig.provider))
        .order_by(LLMRoutingConfig.id.asc())
    )
    routes = list((await db.execute(stmt)).scalars().all())
    return {"items": [serialize_llm_routing(r) for r in routes]}


@router.put("/llm/routing")
async def update_llm_routing(
    payload: UpdateRoutingRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    for item in payload.routes:
        if item.stage not in VALID_STAGES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid stage '{item.stage}'. Expected one of: {', '.join(VALID_STAGES)}.",
            )
        try:
            safe_model = validate_model_name(item.model_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

        prov = (
            await db.execute(
                select(LLMProviderConfig).where(LLMProviderConfig.id == item.provider_id)
            )
        ).scalar_one_or_none()
        if prov is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"LLM provider id={item.provider_id} not found.",
            )

        route = (
            await db.execute(
                select(LLMRoutingConfig).where(LLMRoutingConfig.stage == item.stage)
            )
        ).scalar_one_or_none()
        if route is None:
            route = LLMRoutingConfig(
                stage=item.stage,
                provider_id=item.provider_id,
                model_name=safe_model,
            )
            db.add(route)
        route.provider_id = item.provider_id
        route.model_name = safe_model
        route.temperature = item.temperature
        route.max_tokens = item.max_tokens

    await db.commit()
    return await get_llm_routing(db)


@router.get("/llm/usage")
async def get_llm_usage(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(days=days)

    agg_stmt = (
        select(
            LLMUsageLog.stage,
            func.count(LLMUsageLog.id).label("calls"),
            func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("completion_tokens"),
            func.coalesce(func.sum(LLMUsageLog.estimated_cost_usd), 0.0).label("cost_usd"),
        )
        .where(LLMUsageLog.created_at >= since)
        .group_by(LLMUsageLog.stage)
        .order_by(LLMUsageLog.stage.asc())
    )
    agg_rows = (await db.execute(agg_stmt)).all()

    by_stage: list[dict[str, Any]] = []
    total_calls = 0
    total_prompt = 0
    total_completion = 0
    total_cost = 0.0

    for row in agg_rows:
        calls = int(row.calls or 0)
        p_tok = int(row.prompt_tokens or 0)
        c_tok = int(row.completion_tokens or 0)
        cost = round(float(row.cost_usd or 0.0), 6)
        total_calls += calls
        total_prompt += p_tok
        total_completion += c_tok
        total_cost += cost
        by_stage.append(
            {
                "stage": row.stage,
                "calls": calls,
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "cost_usd": cost,
            }
        )

    recent_stmt = (
        select(LLMUsageLog)
        .where(LLMUsageLog.created_at >= since)
        .order_by(LLMUsageLog.created_at.desc(), LLMUsageLog.id.desc())
        .limit(50)
    )
    recent_logs = list((await db.execute(recent_stmt)).scalars().all())

    return {
        "total_calls": total_calls,
        "total_prompt_tokens": total_prompt,
        "total_completion_tokens": total_completion,
        "total_cost_usd": round(total_cost, 6),
        "by_stage": by_stage,
        "recent_logs": [serialize_usage_log(log) for log in recent_logs],
    }


# ---------------------------------------------------------------------------
# Users & Quotas
# ---------------------------------------------------------------------------


@router.get("/users")
async def list_users(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    users = list((await db.execute(select(User).order_by(User.id.asc()))).scalars().all())
    return {"items": [serialize_user(u) for u in users]}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == current_admin.id:
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot demote their own account.",
            )
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account.",
            )

    removing_active_admin = (
        user.role == "admin"
        and user.is_active
        and (
            (payload.role is not None and payload.role != "admin")
            or payload.is_active is False
        )
    )
    if removing_active_admin:
        active_admin_count = int(
            (
                await db.execute(
                    select(func.count(User.id)).where(
                        User.role == "admin",
                        User.is_active.is_(True),
                    )
                )
            ).scalar_one()
            or 0
        )
        if active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote or deactivate the last active administrator.",
            )

    if payload.role is not None:
        user.role = payload.role
    if payload.daily_grade_quota is not None:
        user.daily_grade_quota = payload.daily_grade_quota
    if payload.daily_gen_quota is not None:
        user.daily_gen_quota = payload.daily_gen_quota
    if payload.is_active is not None:
        user.is_active = payload.is_active

    await db.commit()
    await db.refresh(user)
    return serialize_user(user)
