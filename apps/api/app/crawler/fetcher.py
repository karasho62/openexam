"""Polite async RSS/Atom fetcher with SHA-256 deduplication and open-page text extraction."""

from __future__ import annotations

import asyncio
import calendar
import hashlib
import html
import re
from datetime import UTC, datetime
from typing import Any

import certifi
import feedparser
import httpx
import trafilatura
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.crawler.robots import RobotsCache
from app.db.models import NewsArticle, NewsSource, utcnow

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_MAX_EXTRACTED_CHARS = 4000
_MAX_SUMMARY_CHARS = 1500


def compute_url_hash(url: str) -> str:
    """Compute a deterministic SHA-256 hex digest for URL deduplication."""
    normalized = url.strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _clean_text(raw: str, max_chars: int) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(_HTML_TAG_RE.sub(" ", raw))
    cleaned = _WHITESPACE_RE.sub(" ", unescaped).strip()
    return cleaned[:max_chars]


def _parse_entry_datetime(entry: Any) -> datetime | None:
    for field in ("published_parsed", "updated_parsed"):
        ts = entry.get(field)
        if ts:
            try:
                epoch = calendar.timegm(ts)
                return datetime.fromtimestamp(epoch, tz=UTC)
            except (TypeError, ValueError, OverflowError):
                continue
    return None


def parse_feed_entries(feed_xml: str, max_items: int = 20) -> list[dict[str, Any]]:
    """Parse RSS/Atom XML via feedparser into normalized article dictionaries."""
    parsed = feedparser.parse(feed_xml)
    items: list[dict[str, Any]] = []
    for entry in (parsed.entries or [])[:max_items]:
        url = str(entry.get("link") or "").strip()
        title = _clean_text(str(entry.get("title") or ""), 480)
        if not url or not title:
            continue
        raw_summary = str(entry.get("summary") or entry.get("description") or "")
        summary = _clean_text(raw_summary, _MAX_SUMMARY_CHARS)
        items.append(
            {
                "url": url,
                "url_hash": compute_url_hash(url),
                "title": title,
                "summary": summary,
                "published_at": _parse_entry_datetime(entry),
            }
        )
    return items


async def extract_open_article_text(
    url: str,
    client: httpx.AsyncClient,
    robots_cache: RobotsCache,
    user_agent: str,
    per_domain_delay: float = 0.25,
) -> str:
    """Politely extract plain text from an open, non-paywalled HTML page.

    Strictly honors robots.txt and gracefully returns '' on 401/402/403/429/timeout.
    Never attempts to bypass paywalls or WAFs.
    """
    allowed = await robots_cache.can_fetch(url, user_agent, client)
    if not allowed:
        return ""

    await robots_cache.wait_for_host(url, per_domain_delay)
    try:
        resp = await client.get(url)
    except httpx.HTTPError:
        return ""

    if resp.status_code != 200:
        return ""

    content_type = (resp.headers.get("content-type") or "").lower()
    if content_type and "html" not in content_type and "text" not in content_type:
        return ""

    page_html = resp.text
    if not page_html or len(page_html) < 80:
        return ""

    try:
        extracted = await asyncio.to_thread(
            trafilatura.extract,
            page_html,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
    except Exception:  # noqa: BLE001
        return ""

    if not extracted:
        return ""
    return _WHITESPACE_RE.sub(" ", extracted).strip()[:_MAX_EXTRACTED_CHARS]


async def crawl_pack_sources(
    db: AsyncSession,
    pack_id: str,
    settings: Settings | None = None,
    http_client: httpx.AsyncClient | None = None,
    robots_cache: RobotsCache | None = None,
    per_domain_delay: float = 0.25,
) -> dict[str, Any]:
    """Fetch all enabled NewsSource feeds for a pack and store deduplicated NewsArticle rows."""
    cfg = settings or get_settings()
    cache = robots_cache or RobotsCache()

    stmt = (
        select(NewsSource)
        .where(NewsSource.pack_id == pack_id, NewsSource.is_enabled.is_(True))
        .order_by(NewsSource.id.asc())
    )
    sources = list((await db.execute(stmt)).scalars().all())
    if not sources:
        return {"sources_checked": 0, "fetched_articles": 0, "errors": []}

    existing_hashes_res = await db.execute(
        select(NewsArticle.url_hash).where(NewsArticle.pack_id == pack_id)
    )
    seen_hashes: set[str] = set(existing_hashes_res.scalars().all())

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        verify=certifi.where(),
        timeout=cfg.crawler_timeout_seconds,
        headers={"User-Agent": cfg.crawler_user_agent},
        follow_redirects=True,
    )

    total_new = 0
    errors: list[str] = []

    try:
        for source in sources:
            try:
                allowed = await cache.can_fetch(source.url, cfg.crawler_user_agent, client)
                if not allowed:
                    source.last_fetched_at = utcnow()
                    source.last_status = "skipped: disallowed by robots.txt"
                    continue

                await cache.wait_for_host(source.url, per_domain_delay)
                resp = await client.get(source.url)
                if resp.status_code >= 400:
                    source.last_fetched_at = utcnow()
                    source.last_status = f"http_{resp.status_code}"
                    errors.append(f"{source.name}: HTTP {resp.status_code}")
                    continue

                entries = parse_feed_entries(
                    resp.text, max_items=cfg.crawler_max_articles_per_source
                )
                source_new = 0
                for entry in entries:
                    url_hash = entry["url_hash"]
                    if url_hash in seen_hashes:
                        continue
                    seen_hashes.add(url_hash)

                    extracted = ""
                    if cfg.crawler_fetch_fulltext:
                        extracted = await extract_open_article_text(
                            url=entry["url"],
                            client=client,
                            robots_cache=cache,
                            user_agent=cfg.crawler_user_agent,
                            per_domain_delay=per_domain_delay,
                        )

                    article = NewsArticle(
                        pack_id=pack_id,
                        source_id=source.id,
                        url_hash=url_hash,
                        url=entry["url"],
                        title=entry["title"],
                        summary=entry["summary"],
                        extracted_text=extracted,
                        language=source.language,
                        published_at=entry["published_at"],
                    )
                    db.add(article)
                    source_new += 1
                    total_new += 1

                source.last_fetched_at = utcnow()
                source.last_status = f"ok ({source_new} new)"
            except Exception as exc:  # noqa: BLE001
                source.last_fetched_at = utcnow()
                source.last_status = f"error: {str(exc)[:160]}"
                errors.append(f"{source.name}: {str(exc)[:160]}")
    finally:
        if owns_client:
            await client.aclose()

    await db.commit()
    return {
        "sources_checked": len(sources),
        "fetched_articles": total_new,
        "errors": errors,
    }
