"""Daily Policy Radar router (clusters and ingested articles)."""

from __future__ import annotations

from datetime import date as date_type
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.base import get_db
from app.db.models import NewsArticle, PolicyCluster
from app.routers.serializers import (
    load_articles_by_ids,
    serialize_news_article,
    serialize_policy_cluster,
)

router = APIRouter(prefix="/radar", tags=["radar"])


@router.get("/clusters")
async def list_clusters(
    pack_id: str = Query(default="hk-jre"),
    date: str | None = Query(default=None),
    tension: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    conditions = [PolicyCluster.pack_id == pack_id]

    if date and date.strip():
        try:
            parsed_date = date_type.fromisoformat(date.strip())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date format. Expected YYYY-MM-DD.",
            ) from exc
        conditions.append(PolicyCluster.cluster_date == parsed_date)

    if tension and tension.strip():
        conditions.append(PolicyCluster.tension_archetype == tension.strip())

    total = int(
        (await db.execute(select(func.count(PolicyCluster.id)).where(*conditions))).scalar_one()
        or 0
    )

    stmt = (
        select(PolicyCluster)
        .where(*conditions)
        .order_by(PolicyCluster.cluster_date.desc(), PolicyCluster.score.desc(), PolicyCluster.id.desc())
        .limit(limit)
    )
    clusters = list((await db.execute(stmt)).scalars().all())

    dates_res = await db.execute(
        select(PolicyCluster.cluster_date)
        .distinct()
        .where(PolicyCluster.pack_id == pack_id)
        .order_by(PolicyCluster.cluster_date.desc())
    )
    available_dates = [d.isoformat() for d in dates_res.scalars().all() if d is not None]

    article_ids: set[int] = set()
    for c in clusters:
        for aid in c.source_article_ids_json or []:
            article_ids.add(int(aid))
    articles_by_id = await load_articles_by_ids(db, article_ids)

    return {
        "items": [serialize_policy_cluster(c, articles_by_id) for c in clusters],
        "total": total,
        "available_dates": available_dates,
    }


@router.get("/articles")
async def list_articles(
    pack_id: str = Query(default="hk-jre"),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    total = int(
        (
            await db.execute(
                select(func.count(NewsArticle.id)).where(NewsArticle.pack_id == pack_id)
            )
        ).scalar_one()
        or 0
    )
    stmt = (
        select(NewsArticle)
        .options(selectinload(NewsArticle.source))
        .where(NewsArticle.pack_id == pack_id)
        .order_by(NewsArticle.published_at.desc(), NewsArticle.fetched_at.desc())
        .limit(limit)
    )
    articles = list((await db.execute(stmt)).scalars().all())
    return {
        "items": [serialize_news_article(a) for a in articles],
        "total": total,
    }
