"""Daily news-to-policy topic clustering via fast_screen LLM with pack-delegated fallback."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.byok import BYOKConfig
from app.db.models import NewsArticle, PolicyCluster
from app.llm.router import LLMRouter
from app.llm.types import LLMProviderError
from app.packs.base import ExamPack


def _normalize_cluster_list(raw_output: Any) -> list[dict[str, Any]]:
    if isinstance(raw_output, BaseModel):
        raw_output = raw_output.model_dump()
    if isinstance(raw_output, list):
        return [item for item in raw_output if isinstance(item, dict)]
    if isinstance(raw_output, dict):
        for key in ("clusters", "items", "topics"):
            val = raw_output.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
    return []


async def cluster_recent_articles(
    db: AsyncSession,
    pack: ExamPack,
    llm_router: LLMRouter,
    as_of_date: date | None = None,
    lookback_days: int = 7,
    max_articles: int = 40,
    byok: BYOKConfig | None = None,
    user_id: int | None = None,
    job_id: int | None = None,
) -> list[PolicyCluster]:
    """Cluster recent unclustered NewsArticle records into PolicyCluster rows."""
    target_date = as_of_date or date.today()
    cutoff = datetime.now(UTC) - timedelta(days=lookback_days)

    existing_clusters_res = await db.execute(
        select(PolicyCluster).where(
            PolicyCluster.pack_id == pack.pack_id,
            PolicyCluster.cluster_date == target_date,
        )
    )
    existing_clusters = list(existing_clusters_res.scalars().all())
    already_clustered_ids: set[int] = set()
    existing_titles: set[str] = set()
    for c in existing_clusters:
        existing_titles.add(c.title_zh.strip())
        for aid in c.source_article_ids_json or []:
            already_clustered_ids.add(int(aid))

    art_stmt = (
        select(NewsArticle)
        .options(selectinload(NewsArticle.source))
        .where(
            NewsArticle.pack_id == pack.pack_id,
            NewsArticle.fetched_at >= cutoff,
        )
        .order_by(NewsArticle.published_at.desc(), NewsArticle.fetched_at.desc())
        .limit(max_articles)
    )
    recent_articles = list((await db.execute(art_stmt)).scalars().all())
    unclustered = [a for a in recent_articles if a.id not in already_clustered_ids]
    if not unclustered:
        return []

    taxonomy_ids = [t.id for t in pack.get_taxonomy()]
    article_payload = [
        {
            "id": a.id,
            "title": a.title,
            "summary": a.summary[:500],
            "extracted_text": a.extracted_text[:800],
            "url": a.url,
            "source_name": a.source.name if a.source else "RSS",
            "language": a.language,
            "published_at": a.published_at.isoformat() if a.published_at else "",
        }
        for a in unclustered
    ]

    raw_clusters: list[dict[str, Any]] = []
    try:
        prompt_spec = pack.build_cluster_prompt(
            articles=article_payload, as_of_date=target_date.isoformat()
        )
        llm_result, _ = await llm_router.complete_json(
            stage="fast_screen",
            system_prompt=prompt_spec.system_prompt,
            user_prompt=prompt_spec.user_prompt,
            response_model=pack.cluster_schema_model(),
            response_schema=prompt_spec.response_schema or None,
            byok=byok,
            user_id=user_id,
            job_id=job_id,
            context={
                "pack_id": pack.pack_id,
                "as_of_date": target_date.isoformat(),
                "articles": article_payload,
            },
        )
        raw_clusters = _normalize_cluster_list(llm_result)
    except LLMProviderError:
        raw_clusters = []

    if not raw_clusters:
        raw_clusters = pack.classify_articles_fallback(article_payload)

    batch_ids = [a.id for a in unclustered]
    batch_id_set = set(batch_ids)
    created: list[PolicyCluster] = []

    for idx, item in enumerate(raw_clusters):
        title_zh = str(item.get("title_zh") or item.get("title") or "").strip()[:300]
        title_en = str(item.get("title_en") or title_zh).strip()[:300]
        if not title_zh or title_zh in existing_titles:
            continue
        existing_titles.add(title_zh)

        arch = str(item.get("tension_archetype") or "").strip()
        if taxonomy_ids and arch not in taxonomy_ids:
            fallback_one = pack.classify_articles_fallback(
                [
                    {
                        "id": None,
                        "title": title_zh,
                        "summary": f"{title_en} {item.get('policy_summary', '')}",
                        "extracted_text": "",
                    }
                ]
            )
            inferred = (
                str(fallback_one[0].get("tension_archetype") or "")
                if fallback_one
                else ""
            )
            arch = inferred if inferred in taxonomy_ids else taxonomy_ids[0]

        raw_ids = item.get("source_article_ids") or []
        linked_ids = [
            int(aid) for aid in raw_ids if isinstance(aid, int) and aid in batch_id_set
        ]
        if not linked_ids and batch_ids:
            linked_ids = [batch_ids[idx % len(batch_ids)]]

        stakeholders_raw = item.get("stakeholders") or []
        stakeholders = [str(s).strip() for s in stakeholders_raw if str(s).strip()][:10]

        try:
            score = max(0, min(100, int(item.get("score", 75))))
        except (TypeError, ValueError):
            score = 75

        cluster = PolicyCluster(
            pack_id=pack.pack_id,
            cluster_date=target_date,
            title_zh=title_zh,
            title_en=title_en,
            tension_archetype=arch,
            policy_summary=str(item.get("policy_summary") or title_zh).strip(),
            stakeholders_json=stakeholders,
            source_article_ids_json=linked_ids,
            score=score,
            status="ready",
        )
        db.add(cluster)
        created.append(cluster)

    await db.commit()
    for c in created:
        await db.refresh(c)
    return created
