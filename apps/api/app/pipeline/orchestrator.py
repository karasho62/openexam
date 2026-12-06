"""Exam paper generation orchestrator: blueprint -> paper_draft -> verify/repair -> answer_key."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.byok import BYOKConfig
from app.crawler.clusterer import cluster_recent_articles
from app.crawler.fetcher import crawl_pack_sources
from app.db.models import ExamPaper, PipelineJob, PolicyCluster, SchedulerSettings, utcnow
from app.llm.router import LLMRouter
from app.packs.base import ExamPack, VerificationReport
from app.packs.registry import registry


class PaperVerificationError(Exception):
    """Raised when a generated paper fails deterministic verification after all repair retries."""


def _pack_code_token(pack_id: str, code_token: str | None = None) -> str:
    if code_token and code_token.strip():
        return code_token.strip().upper()
    if pack_id in registry.list_ids():
        return registry.get(pack_id).code_token.strip().upper()
    parts = [p for p in pack_id.replace("_", "-").split("-") if p]
    return (parts[-1] if parts else "EXAM").upper()


async def generate_paper_code(
    db: AsyncSession,
    pack_id: str,
    as_of_date: date | None = None,
    code_token: str | None = None,
) -> str:
    """Allocate a unique human-readable paper code like 2026-JRE-20261206-01."""
    target_date = as_of_date or date.today()
    token = _pack_code_token(pack_id, code_token=code_token)
    prefix = f"{target_date.year}-{token}-{target_date.strftime('%Y%m%d')}-"

    res = await db.execute(
        select(ExamPaper.paper_code).where(ExamPaper.paper_code.like(f"{prefix}%"))
    )
    existing = set(res.scalars().all())
    seq = 1
    while True:
        candidate = f"{prefix}{seq:02d}"
        if candidate not in existing:
            return candidate
        seq += 1


def _build_topic_dict(
    *,
    cluster: PolicyCluster | None,
    custom_topic: str | None,
    custom_context: str | None,
    fallback_tension: str,
    fallback_zh: str,
    fallback_en: str,
) -> dict[str, Any]:
    if cluster is not None:
        return {
            "cluster_id": cluster.id,
            "title_zh": cluster.title_zh,
            "title_en": cluster.title_en,
            "tension_archetype": cluster.tension_archetype,
            "policy_summary": cluster.policy_summary,
            "stakeholders": list(cluster.stakeholders_json or []),
            "custom_context": custom_context or "",
        }
    if custom_topic:
        return {
            "cluster_id": None,
            "title_zh": custom_topic,
            "title_en": custom_topic,
            "tension_archetype": fallback_tension,
            "policy_summary": custom_context or custom_topic,
            "stakeholders": ["市民大眾", "特區政府", "相關業界持份者"],
            "custom_context": custom_context or "",
        }
    return {
        "cluster_id": None,
        "title_zh": fallback_zh,
        "title_en": fallback_en,
        "tension_archetype": fallback_tension,
        "policy_summary": custom_context or fallback_zh,
        "stakeholders": ["市民大眾", "特區政府", "相關業界持份者"],
        "custom_context": custom_context or "",
    }


async def generate_single_paper(
    *,
    db: AsyncSession,
    pack: ExamPack,
    llm_router: LLMRouter,
    difficulty_mode: str = "realistic",
    cluster: PolicyCluster | None = None,
    en_cluster: PolicyCluster | None = None,
    custom_topic: str | None = None,
    custom_context: str | None = None,
    byok: BYOKConfig | None = None,
    user_id: int | None = None,
    job_id: int | None = None,
    as_of_date: date | None = None,
    variant: int = 0,
    is_published: bool = True,
    mark_clusters_used: bool = True,
) -> ExamPaper:
    """Run blueprint -> paper_draft -> verify/repair -> answer_key + key verification -> save."""
    target_date = as_of_date or date.today()
    date_str = target_date.isoformat()

    taxonomy = pack.get_taxonomy()
    cn_fallback_tension = (
        taxonomy[variant % len(taxonomy)].id if taxonomy else "general"
    )
    en_fallback_tension = (
        taxonomy[(variant + 1) % len(taxonomy)].id if taxonomy else "general"
    )

    cn_topic = _build_topic_dict(
        cluster=cluster,
        custom_topic=custom_topic,
        custom_context=custom_context,
        fallback_tension=cn_fallback_tension,
        fallback_zh="公共政策優先次序與資源配置檢討",
        fallback_en="Public Policy Resource Allocation Review",
    )
    en_topic = _build_topic_dict(
        cluster=en_cluster or cluster,
        custom_topic=custom_topic if en_cluster is None else None,
        custom_context=custom_context,
        fallback_tension=en_fallback_tension,
        fallback_zh="公共服務可持續發展個案研究",
        fallback_en="Public Service Sustainability Case Study",
    )

    # Stage 1: Blueprint
    bp_prompt = pack.build_blueprint_prompt(
        cn_topic=cn_topic,
        en_topic=en_topic,
        difficulty_mode=difficulty_mode,
        as_of_date=date_str,
    )
    blueprint_raw, _ = await llm_router.complete_json(
        stage="blueprint",
        system_prompt=bp_prompt.system_prompt,
        user_prompt=bp_prompt.user_prompt,
        response_model=pack.blueprint_schema_model(),
        response_schema=bp_prompt.response_schema or None,
        byok=byok,
        user_id=user_id,
        job_id=job_id,
        context={
            "pack_id": pack.pack_id,
            "difficulty_mode": difficulty_mode,
            "as_of_date": date_str,
            "cn_topic": cn_topic,
            "en_topic": en_topic,
            "variant": variant,
        },
    )
    if isinstance(blueprint_raw, BaseModel):
        blueprint: dict[str, Any] = blueprint_raw.model_dump()
    elif isinstance(blueprint_raw, dict):
        blueprint = blueprint_raw
    else:
        blueprint = {"blueprint": blueprint_raw}

    # Stage 2: Paper Draft + Deterministic Verification (with up to 2 automatic LLM repair loops)
    paper_model_cls = pack.paper_schema_model()
    repair_errors: list[str] | None = None
    paper_dict: dict[str, Any] | None = None
    report: VerificationReport | None = None

    for attempt in range(3):
        paper_prompt = pack.build_paper_prompt(
            blueprint=blueprint,
            difficulty_mode=difficulty_mode,
            as_of_date=date_str,
            repair_errors=repair_errors,
        )
        paper_result, _ = await llm_router.complete_json(
            stage="paper_draft",
            system_prompt=paper_prompt.system_prompt,
            user_prompt=paper_prompt.user_prompt,
            response_model=paper_model_cls,
            response_schema=paper_prompt.response_schema or None,
            byok=byok,
            user_id=user_id,
            job_id=job_id,
            context={
                "pack_id": pack.pack_id,
                "difficulty_mode": difficulty_mode,
                "as_of_date": date_str,
                "blueprint": blueprint,
                "cn_topic": cn_topic,
                "en_topic": en_topic,
                "variant": variant,
                "repair_attempt": attempt,
            },
        )
        candidate = (
            paper_result.model_dump()
            if isinstance(paper_result, BaseModel)
            else dict(paper_result)
        )
        candidate["pack_id"] = pack.pack_id
        candidate["difficulty_mode"] = difficulty_mode

        report = pack.verify_paper(candidate, difficulty_mode)
        if report.passed:
            paper_dict = candidate
            break

        repair_errors = list(report.errors) or [
            check.message for check in report.checks if not check.passed
        ]

    if paper_dict is None or report is None or not report.passed:
        summary = "; ".join((repair_errors or ["unknown verification failure"])[:5])
        raise PaperVerificationError(
            f"Generated paper failed deterministic verification after 2 repair attempts: {summary}"
        )

    # Stage 3: Answer Key & Marking Analysis + Deterministic Answer-Key Verification (1 repair retry)
    ak_model_cls = pack.answer_key_schema_model()
    ak_repair_errors: list[str] | None = None
    ak_dict: dict[str, Any] | None = None
    ak_report: VerificationReport | None = None

    for ak_attempt in range(2):
        ak_prompt = pack.build_answer_key_prompt(
            paper_json=paper_dict,
            blueprint=blueprint,
            difficulty_mode=difficulty_mode,
        )
        ak_user_prompt = ak_prompt.user_prompt
        if ak_repair_errors:
            formatted = "\n".join(f"- {err}" for err in ak_repair_errors)
            ak_user_prompt = (
                f"{ak_user_prompt}\n\n"
                "=== ANSWER KEY VERIFICATION REPAIR REQUIRED ===\n"
                "Your previous answer key failed deterministic verification:\n"
                f"{formatted}\n"
                "Ensure EVERY planted trap_id from both questions has a concrete, non-empty "
                "resolution in trap_resolutions."
            )

        ak_result, _ = await llm_router.complete_json(
            stage="answer_key",
            system_prompt=ak_prompt.system_prompt,
            user_prompt=ak_user_prompt,
            response_model=ak_model_cls,
            response_schema=ak_prompt.response_schema or None,
            byok=byok,
            user_id=user_id,
            job_id=job_id,
            context={
                "pack_id": pack.pack_id,
                "difficulty_mode": difficulty_mode,
                "paper_json": paper_dict,
                "blueprint": blueprint,
                "variant": variant,
                "repair_attempt": ak_attempt,
            },
        )
        candidate_ak = (
            ak_result.model_dump() if isinstance(ak_result, BaseModel) else dict(ak_result)
        )
        ak_report = pack.verify_answer_key(paper_dict, candidate_ak)
        if ak_report.passed:
            ak_dict = candidate_ak
            break

        ak_repair_errors = list(ak_report.errors) or [
            check.message for check in ak_report.checks if not check.passed
        ]

    if ak_dict is None or ak_report is None or not ak_report.passed:
        summary = "; ".join((ak_repair_errors or ["answer key verification failed"])[:5])
        raise PaperVerificationError(
            f"Generated answer key failed deterministic verification after repair retry: {summary}"
        )

    combined_report = VerificationReport(
        passed=report.passed and ak_report.passed,
        checks=[*report.checks, *ak_report.checks],
        errors=[*report.errors, *ak_report.errors],
        warnings=[*report.warnings, *ak_report.warnings],
    )

    cn_q = paper_dict.get("chinese_question") or {}
    en_q = paper_dict.get("english_question") or {}
    title_zh = str(cn_q.get("title") or cn_topic["title_zh"])[:300]
    title_en = str(en_q.get("title") or en_topic["title_en"])[:300]
    tensions = list(
        dict.fromkeys(
            str(t)
            for t in (
                cn_q.get("tension_archetype"),
                en_q.get("tension_archetype"),
            )
            if t
        )
    )

    cn_cluster_id = cluster.id if cluster is not None else None
    en_cluster_id = (
        en_cluster.id
        if en_cluster is not None and (cluster is None or en_cluster.id != cluster.id)
        else None
    )

    exam_paper: ExamPaper | None = None
    last_integrity_err: IntegrityError | None = None
    for _ in range(3):
        paper_code = await generate_paper_code(
            db, pack.pack_id, target_date, code_token=pack.code_token
        )
        candidate_row = ExamPaper(
            pack_id=pack.pack_id,
            paper_code=paper_code,
            title_zh=title_zh,
            title_en=title_en,
            difficulty_mode=difficulty_mode,
            tension_archetypes_json=tensions,
            source_cluster_id=cn_cluster_id,
            paper_json=paper_dict,
            answer_key_json=ak_dict,
            verification_report_json=combined_report.model_dump(),
            is_published=is_published,
            created_by=user_id,
        )
        db.add(candidate_row)

        if mark_clusters_used:
            if cn_cluster_id is not None:
                c_row = (
                    await db.execute(select(PolicyCluster).where(PolicyCluster.id == cn_cluster_id))
                ).scalar_one_or_none()
                if c_row is not None:
                    c_row.status = "used"
            if en_cluster_id is not None:
                ec_row = (
                    await db.execute(select(PolicyCluster).where(PolicyCluster.id == en_cluster_id))
                ).scalar_one_or_none()
                if ec_row is not None:
                    ec_row.status = "used"

        try:
            await db.commit()
            await db.refresh(candidate_row)
            exam_paper = candidate_row
            break
        except IntegrityError as exc:
            await db.rollback()
            last_integrity_err = exc

    if exam_paper is None:
        assert last_integrity_err is not None
        raise last_integrity_err

    return exam_paper


def _select_diverse_cluster_pairs(
    clusters: list[PolicyCluster],
    count: int,
) -> list[tuple[PolicyCluster | None, PolicyCluster | None]]:
    """Select top clusters maximizing diversity across tension archetypes."""
    if not clusters:
        return [(None, None) for _ in range(count)]

    # Order: ready first, then highest score, then newest date
    ordered = sorted(
        clusters,
        key=lambda c: (0 if c.status == "ready" else 1, -c.score, -c.cluster_date.toordinal()),
    )

    # First pick one best cluster per tension archetype to ensure breadth across archetypes
    diverse_pool: list[PolicyCluster] = []
    seen_archetypes: set[str] = set()
    remainder: list[PolicyCluster] = []
    for c in ordered:
        if c.tension_archetype not in seen_archetypes:
            seen_archetypes.add(c.tension_archetype)
            diverse_pool.append(c)
        else:
            remainder.append(c)
    pool = diverse_pool + remainder

    pairs: list[tuple[PolicyCluster | None, PolicyCluster | None]] = []
    pool_len = len(pool)
    for idx in range(count):
        if pool_len >= 2:
            cn_cluster = pool[(idx * 2) % pool_len]
            en_cluster = pool[(idx * 2 + 1) % pool_len]
        else:
            cn_cluster = pool[0]
            en_cluster = pool[0]
        pairs.append((cn_cluster, en_cluster))
    return pairs


async def run_daily_batch(
    *,
    db: AsyncSession,
    pack: ExamPack,
    llm_router: LLMRouter,
    paper_count: int | None = None,
    difficulty_mode: str | None = None,
    run_crawl: bool = True,
    triggered_by: int | None = None,
    as_of_date: date | None = None,
) -> tuple[PipelineJob, list[ExamPaper]]:
    """Execute the daily crawl -> cluster -> multi-paper generation batch tracked in PipelineJob."""
    target_date = as_of_date or date.today()

    sched_res = await db.execute(
        select(SchedulerSettings).where(SchedulerSettings.pack_id == pack.pack_id)
    )
    sched = sched_res.scalar_one_or_none()
    resolved_count = max(
        1,
        paper_count
        if paper_count is not None
        else (sched.daily_paper_count if sched else 2),
    )
    resolved_mode = (
        difficulty_mode
        if difficulty_mode is not None
        else (sched.default_mode if sched else "realistic")
    )

    job = PipelineJob(
        job_type="daily_batch",
        pack_id=pack.pack_id,
        status="running",
        progress_json={
            "phase": "starting",
            "target_papers": resolved_count,
            "difficulty_mode": resolved_mode,
        },
        result_paper_ids_json=[],
        triggered_by=triggered_by,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    job_id = job.id

    generated: list[ExamPaper] = []
    try:
        crawl_stats: dict[str, Any] = {"skipped": True}
        created_clusters = 0

        if run_crawl:
            job.progress_json = {**job.progress_json, "phase": "crawling"}
            await db.commit()
            crawl_stats = await crawl_pack_sources(db, pack_id=pack.pack_id)

            job.progress_json = {
                **job.progress_json,
                "phase": "clustering",
                "fetched_articles": crawl_stats.get("fetched_articles", 0),
            }
            await db.commit()
            new_clusters = await cluster_recent_articles(
                db=db,
                pack=pack,
                llm_router=llm_router,
                as_of_date=target_date,
                user_id=triggered_by,
                job_id=job_id,
            )
            created_clusters = len(new_clusters)

        clusters_res = await db.execute(
            select(PolicyCluster)
            .where(PolicyCluster.pack_id == pack.pack_id)
            .order_by(PolicyCluster.cluster_date.desc(), PolicyCluster.score.desc())
            .limit(40)
        )
        available_clusters = list(clusters_res.scalars().all())
        pairs = _select_diverse_cluster_pairs(available_clusters, resolved_count)

        for idx, (cn_cluster, en_cluster) in enumerate(pairs):
            job.progress_json = {
                **job.progress_json,
                "phase": f"generating_paper_{idx + 1}_of_{resolved_count}",
                "created_clusters": created_clusters,
                "completed_papers": len(generated),
            }
            await db.commit()

            paper = await generate_single_paper(
                db=db,
                pack=pack,
                llm_router=llm_router,
                difficulty_mode=resolved_mode,
                cluster=cn_cluster,
                en_cluster=en_cluster,
                user_id=triggered_by,
                job_id=job_id,
                as_of_date=target_date,
                variant=idx,
            )
            generated.append(paper)

        job = (
            await db.execute(select(PipelineJob).where(PipelineJob.id == job_id))
        ).scalar_one()
        job.status = "succeeded"
        job.result_paper_ids_json = [p.id for p in generated]
        job.progress_json = {
            "phase": "succeeded",
            "target_papers": resolved_count,
            "completed_papers": len(generated),
            "difficulty_mode": resolved_mode,
            "crawl": crawl_stats,
            "created_clusters": created_clusters,
        }
        job.finished_at = utcnow()
        await db.commit()
        await db.refresh(job)
        return job, generated
    except Exception as exc:
        await db.rollback()
        failed_job = (
            await db.execute(select(PipelineJob).where(PipelineJob.id == job_id))
        ).scalar_one_or_none()
        if failed_job is not None:
            failed_job.status = "failed"
            failed_job.error_message = str(exc)[:1000]
            failed_job.result_paper_ids_json = [p.id for p in generated]
            failed_job.finished_at = utcnow()
            await db.commit()
            await db.refresh(failed_job)
        raise
