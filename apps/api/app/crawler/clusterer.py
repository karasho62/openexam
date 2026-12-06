"""Daily news-to-policy topic clustering via fast_screen LLM with deterministic fallback."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.byok import BYOKConfig
from app.db.models import NewsArticle, PolicyCluster
from app.llm.router import LLMRouter
from app.llm.types import LLMProviderError
from app.packs.base import ExamPack

_ARCHETYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "tech_new_economy": (
        "網約車",
        "的士",
        "人工智能",
        "ai",
        "平台",
        "科技",
        "數碼",
        "創科",
        "ride-hailing",
        "platform",
        "digital",
    ),
    "welfare_distribution": (
        "醫療",
        "急症",
        "公屋",
        "房屋",
        "長者",
        "福利",
        "扶貧",
        "津貼",
        "healthcare",
        "housing",
        "welfare",
        "pension",
    ),
    "economy_industry": (
        "經濟",
        "財政",
        "預算案",
        "盛事",
        "旅遊",
        "人才",
        "貿易",
        "金融",
        "economy",
        "budget",
        "tourism",
        "talent",
    ),
    "regulation_freedom": (
        "規管",
        "控煙",
        "禁煙",
        "私隱",
        "監管",
        "牌照",
        "執法",
        "regulation",
        "tobacco",
        "privacy",
        "licensing",
    ),
    "resources_environment": (
        "垃圾",
        "回收",
        "環保",
        "減廢",
        "填海",
        "土地",
        "能源",
        "碳中和",
        "waste",
        "recycling",
        "climate",
        "land",
    ),
    "social_consensus": (
        "教育",
        "社區",
        "文化",
        "保育",
        "價值",
        "青年",
        "家庭",
        "education",
        "heritage",
        "community",
        "youth",
    ),
}


def _classify_archetype(text: str, valid_ids: list[str]) -> str:
    lower = text.lower()
    best_id = valid_ids[0] if valid_ids else "welfare_distribution"
    best_hits = 0
    for arch_id in valid_ids:
        keywords = _ARCHETYPE_KEYWORDS.get(arch_id, ())
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_id = arch_id
    return best_id


def _deterministic_fallback_clusters(
    articles: list[NewsArticle],
    valid_archetypes: list[str],
) -> list[dict[str, Any]]:
    """Group articles deterministically by inferred tension archetype when LLM is unavailable."""
    grouped: dict[str, list[NewsArticle]] = {}
    for art in articles:
        blob = f"{art.title} {art.summary} {art.extracted_text[:400]}"
        arch = _classify_archetype(blob, valid_archetypes)
        grouped.setdefault(arch, []).append(art)

    results: list[dict[str, Any]] = []
    for arch, group in grouped.items():
        lead = group[0]
        combined_summary = " ".join(
            (a.summary or a.title) for a in group[:3]
        ).strip()[:600]
        results.append(
            {
                "title_zh": lead.title[:280],
                "title_en": f"Policy Focus: {lead.title[:200]}",
                "tension_archetype": arch,
                "policy_summary": combined_summary or lead.title,
                "stakeholders": ["市民大眾", "特區政府相關政策局", "業界持份者"],
                "source_article_ids": [a.id for a in group],
                "score": min(92, 72 + len(group) * 5),
            }
        )
    return results


def _normalize_cluster_list(raw_output: Any) -> list[dict[str, Any]]:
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
            byok=byok,
            user_id=user_id,
            job_id=job_id,
            context={
                "as_of_date": target_date.isoformat(),
                "articles": article_payload,
            },
        )
        raw_clusters = _normalize_cluster_list(llm_result)
    except LLMProviderError:
        raw_clusters = []

    if not raw_clusters:
        raw_clusters = _deterministic_fallback_clusters(unclustered, taxonomy_ids)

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
            arch = _classify_archetype(
                f"{title_zh} {title_en} {item.get('policy_summary', '')}",
                taxonomy_ids,
            )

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
