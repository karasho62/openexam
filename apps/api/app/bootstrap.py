"""Idempotent startup bootstrap: DB tables, packs, admin, LLM defaults, sources, and showcase seed."""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import hash_password_async
from app.config import Settings, get_settings
from app.db.base import create_all_tables, get_session_factory
from app.db.models import (
    ExamPaper,
    LLMProviderConfig,
    LLMRoutingConfig,
    NewsSource,
    PolicyCluster,
    SchedulerSettings,
    User,
)
from app.llm.crypto import encrypt_secret
from app.llm.providers import MockProvider
from app.llm.router import LLMRouter
from app.llm.types import STAGE_DEFAULTS, VALID_STAGES, LLMRequest
from app.packs import register_builtin_packs, registry
from app.packs.base import ExamPack
from app.pipeline.orchestrator import generate_single_paper

logger = logging.getLogger(__name__)


async def _seed_admin_user(db: AsyncSession, cfg: Settings) -> User:
    email = cfg.admin_email.strip().lower()
    admin = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if admin is None:
        admin = User(
            email=email,
            password_hash=await hash_password_async(cfg.admin_password),
            display_name=cfg.admin_display_name,
            role="admin",
            daily_grade_quota=999,
            daily_gen_quota=999,
            is_active=True,
        )
        db.add(admin)
        await db.commit()
        await db.refresh(admin)
    return admin


async def _upsert_provider(
    db: AsyncSession,
    *,
    name: str,
    provider_type: str,
    models: list[str],
    base_url: str | None = None,
    api_key: str | None = None,
    cfg: Settings,
) -> LLMProviderConfig:
    existing = (
        await db.execute(select(LLMProviderConfig).where(LLMProviderConfig.name == name))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    encrypted = encrypt_secret(api_key, settings=cfg) if api_key else None
    provider = LLMProviderConfig(
        name=name,
        provider_type=provider_type,
        base_url=base_url,
        api_key_encrypted=encrypted,
        models_json=models,
        is_enabled=True,
    )
    db.add(provider)
    await db.commit()
    await db.refresh(provider)
    return provider


async def _seed_llm_defaults(db: AsyncSession, cfg: Settings) -> LLMProviderConfig:
    mock_provider = await _upsert_provider(
        db,
        name="Mock (Local Dev)",
        provider_type="mock",
        models=["mock-jre-v1"],
        cfg=cfg,
    )

    primary_real: tuple[LLMProviderConfig, str, str] | None = None

    if cfg.openai_api_key.strip():
        openai_prov = await _upsert_provider(
            db,
            name="OpenAI",
            provider_type="openai",
            base_url=cfg.openai_base_url,
            api_key=cfg.openai_api_key.strip(),
            models=["gpt-4o", "gpt-4o-mini", "gpt-4.1"],
            cfg=cfg,
        )
        if primary_real is None:
            primary_real = (openai_prov, "gpt-4o-mini", "gpt-4o")

    if cfg.anthropic_api_key.strip():
        anth_prov = await _upsert_provider(
            db,
            name="Anthropic",
            provider_type="anthropic",
            base_url="https://api.anthropic.com",
            api_key=cfg.anthropic_api_key.strip(),
            models=[
                "claude-3-5-sonnet-latest",
                "claude-3-5-haiku-latest",
                "claude-3-7-sonnet-latest",
            ],
            cfg=cfg,
        )
        if primary_real is None:
            primary_real = (anth_prov, "claude-3-5-haiku-latest", "claude-3-5-sonnet-latest")

    if cfg.gemini_api_key.strip():
        gem_prov = await _upsert_provider(
            db,
            name="Google Gemini",
            provider_type="gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta",
            api_key=cfg.gemini_api_key.strip(),
            models=["gemini-2.5-pro", "gemini-2.5-flash"],
            cfg=cfg,
        )
        if primary_real is None:
            primary_real = (gem_prov, "gemini-2.5-flash", "gemini-2.5-pro")

    for stage in VALID_STAGES:
        existing_route = (
            await db.execute(select(LLMRoutingConfig).where(LLMRoutingConfig.stage == stage))
        ).scalar_one_or_none()
        if existing_route is None:
            temp, max_tok = STAGE_DEFAULTS.get(stage, (0.3, 4096))
            if primary_real is not None:
                target_prov, fast_model, strong_model = primary_real
                model_name = fast_model if stage == "fast_screen" else strong_model
            else:
                target_prov = mock_provider
                model_name = "mock-jre-v1"
            db.add(
                LLMRoutingConfig(
                    stage=stage,
                    provider_id=target_prov.id,
                    model_name=model_name,
                    temperature=temp,
                    max_tokens=max_tok,
                )
            )
    await db.commit()
    return primary_real[0] if primary_real is not None else mock_provider


async def _seed_pack_sources_and_scheduler(
    db: AsyncSession, pack: ExamPack, cfg: Settings
) -> None:
    existing_urls = set(
        (
            await db.execute(
                select(NewsSource.url).where(NewsSource.pack_id == pack.pack_id)
            )
        )
        .scalars()
        .all()
    )
    for seed in pack.get_default_sources():
        if seed.url not in existing_urls:
            db.add(
                NewsSource(
                    pack_id=pack.pack_id,
                    name=seed.name,
                    url=seed.url,
                    source_type=seed.source_type,
                    language=seed.language,
                    category=seed.category,
                    is_enabled=seed.is_enabled,
                )
            )
            existing_urls.add(seed.url)

    sched = (
        await db.execute(
            select(SchedulerSettings).where(SchedulerSettings.pack_id == pack.pack_id)
        )
    ).scalar_one_or_none()
    if sched is None:
        db.add(
            SchedulerSettings(
                pack_id=pack.pack_id,
                enabled=cfg.scheduler_enabled,
                cron_expr=cfg.daily_crawl_cron,
                timezone=cfg.scheduler_timezone,
                daily_paper_count=cfg.default_daily_paper_count,
                default_mode=cfg.default_difficulty_mode,
            )
        )
    await db.commit()


async def _seed_initial_showcase(
    db: AsyncSession,
    pack: ExamPack,
    cfg: Settings,
) -> None:
    """Seed initial PolicyClusters and 1 verified showcase ExamPaper on an empty database."""
    today = date.today()
    cluster_count = int(
        (
            await db.execute(
                select(func.count(PolicyCluster.id)).where(PolicyCluster.pack_id == pack.pack_id)
            )
        ).scalar_one()
        or 0
    )

    first_cluster: PolicyCluster | None = None
    if cluster_count == 0:
        mock_provider = MockProvider()
        resp = await mock_provider.complete(
            LLMRequest(
                stage="fast_screen",
                system_prompt="Seed clusters",
                user_prompt="Seed initial daily clusters",
                model="mock-jre-v1",
                context={
                    "pack_id": pack.pack_id,
                    "as_of_date": today.isoformat(),
                    "articles": [],
                },
            )
        )
        parsed = json.loads(resp.content)
        raw_clusters: list[dict[str, Any]] = (
            parsed
            if isinstance(parsed, list)
            else (parsed.get("clusters") or parsed.get("items") or [])
        )
        taxonomy_ids = [t.id for t in pack.get_taxonomy()]
        for item in raw_clusters:
            if not isinstance(item, dict):
                continue
            arch = str(item.get("tension_archetype") or "")
            if taxonomy_ids and arch not in taxonomy_ids:
                arch = taxonomy_ids[0]
            cluster = PolicyCluster(
                pack_id=pack.pack_id,
                cluster_date=today,
                title_zh=str(item.get("title_zh") or "公共政策議題")[:300],
                title_en=str(item.get("title_en") or "Public Policy Topic")[:300],
                tension_archetype=arch,
                policy_summary=str(item.get("policy_summary") or ""),
                stakeholders_json=[str(s) for s in (item.get("stakeholders") or [])],
                source_article_ids_json=[],
                score=max(0, min(100, int(item.get("score", 85)))),
                status="ready",
            )
            db.add(cluster)
            if first_cluster is None:
                first_cluster = cluster
        await db.commit()
        if first_cluster is not None:
            await db.refresh(first_cluster)

    paper_count = int(
        (
            await db.execute(
                select(func.count(ExamPaper.id)).where(ExamPaper.pack_id == pack.pack_id)
            )
        ).scalar_one()
        or 0
    )
    if paper_count == 0:
        mock_router = LLMRouter(db, settings=cfg, provider_override=MockProvider())
        await generate_single_paper(
            db=db,
            pack=pack,
            llm_router=mock_router,
            difficulty_mode=cfg.default_difficulty_mode,
            cluster=first_cluster,
            as_of_date=today,
            variant=0,
        )


async def bootstrap_application(
    db: AsyncSession | None = None,
    settings: Settings | None = None,
) -> None:
    """Idempotently initialize schema, built-in packs, admin, LLM routes, sources, and showcase."""
    cfg = settings or get_settings()
    await create_all_tables()
    register_builtin_packs()

    async def _run(session: AsyncSession) -> None:
        await _seed_admin_user(session, cfg)
        await _seed_llm_defaults(session, cfg)
        for pack_id in registry.list_ids():
            pack = registry.get(pack_id)
            await _seed_pack_sources_and_scheduler(session, pack, cfg)
            if cfg.should_seed_initial_showcase:
                try:
                    await _seed_initial_showcase(session, pack, cfg)
                except Exception:  # noqa: BLE001
                    logger.exception("Showcase seed skipped for pack '%s'", pack_id)

    if db is not None:
        await _run(db)
    else:
        factory = get_session_factory()
        async with factory() as session:
            await _run(session)
