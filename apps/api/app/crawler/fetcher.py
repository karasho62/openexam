"""Polite concurrent RSS/Atom fetcher with SSRF redirect checks, 5MB cap, and title dedup."""

from __future__ import annotations

import asyncio
import calendar
import hashlib
import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urljoin, urlparse

import certifi
import feedparser
import httpx
import trafilatura
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.crawler.robots import RobotsCache
from app.db.models import NewsArticle, NewsSource, utcnow
from app.security_net import validate_outbound_url

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_MAX_EXTRACTED_CHARS = 4000
_MAX_SUMMARY_CHARS = 1500
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB hard stream cap
_MAX_REDIRECT_HOPS = 3
_GLOBAL_CONCURRENCY = 6

_CJK_SEQ_RE = re.compile(r"[\u4e00-\u9fff]+")
_ASCII_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_TITLE_SUFFIX_SPLIT_RE = re.compile(r"\s+[\-|–—|｜]\s+[^\-|–—|｜]{1,40}$")
_BRACKET_PREFIX_RE = re.compile(r"^(?:【[^】]{1,20}】|\[[^\]]{1,20}\])\s*")

# Shared module-level robots.txt cache reused across crawls.
_SHARED_ROBOTS_CACHE = RobotsCache()


def compute_url_hash(url: str) -> str:
    """Compute a deterministic SHA-256 hex digest for URL deduplication."""
    normalized = url.strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_title_tokens(title: str) -> set[str]:
    """Extract normalized CJK character bigrams and lowercase alphanumeric word tokens."""
    text = unicodedata.normalize("NFKC", title or "").strip()
    text = _BRACKET_PREFIX_RE.sub("", text)
    text = _TITLE_SUFFIX_SPLIT_RE.sub("", text)
    lower = text.lower()

    tokens: set[str] = set(_ASCII_WORD_RE.findall(lower))
    for seq in _CJK_SEQ_RE.findall(lower):
        if len(seq) == 1:
            tokens.add(seq)
        else:
            for i in range(len(seq) - 1):
                tokens.add(seq[i : i + 2])
    return tokens


def compute_title_simhash(tokens: set[str]) -> int:
    """Compute a deterministic 64-bit SimHash fingerprint from normalized title tokens."""
    if not tokens:
        return 0
    weights = [0] * 64
    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        for bit in range(64):
            if (val >> bit) & 1:
                weights[bit] += 1
            else:
                weights[bit] -= 1
    fingerprint = 0
    for bit in range(64):
        if weights[bit] > 0:
            fingerprint |= 1 << bit
    return fingerprint


def _hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def titles_are_similar(title_a: str, title_b: str) -> bool:
    """Return True if two headlines represent the same syndicated news story."""
    tok_a = normalize_title_tokens(title_a)
    tok_b = normalize_title_tokens(title_b)
    if not tok_a or not tok_b:
        return False
    return _token_sets_are_similar(
        tok_a, compute_title_simhash(tok_a), tok_b, compute_title_simhash(tok_b)
    )


def _token_sets_are_similar(
    tok_a: set[str],
    hash_a: int,
    tok_b: set[str],
    hash_b: int,
) -> bool:
    union_len = len(tok_a | tok_b)
    if union_len == 0:
        return False
    jaccard = len(tok_a & tok_b) / union_len
    if jaccard >= 0.72:
        return True
    if min(len(tok_a), len(tok_b)) >= 6 and _hamming_distance(hash_a, hash_b) <= 6 and jaccard >= 0.55:
        return True
    return False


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


@dataclass
class _FetchOutcome:
    allowed: bool
    status_code: int
    content_type: str
    text: str
    final_url: str


async def _safe_stream_get(
    url: str,
    client: httpx.AsyncClient,
    robots_cache: RobotsCache,
    user_agent: str,
    per_domain_delay: float,
    *,
    max_bytes: int = _MAX_RESPONSE_BYTES,
    max_redirects: int = _MAX_REDIRECT_HOPS,
) -> _FetchOutcome:
    """Fetch a URL with SSRF + robots.txt re-validation on every redirect hop and 5MB body cap."""
    current_url = url
    for hop in range(max_redirects + 1):
        validate_outbound_url(current_url, require_https=False, allow_private=False)
        allowed = await robots_cache.can_fetch(current_url, user_agent, client)
        if not allowed:
            return _FetchOutcome(
                allowed=False,
                status_code=0,
                content_type="",
                text="",
                final_url=current_url,
            )

        await robots_cache.wait_for_host(current_url, per_domain_delay, user_agent=user_agent)

        async with client.stream("GET", current_url, follow_redirects=False) as resp:
            if resp.status_code in {301, 302, 303, 307, 308} and resp.headers.get("location"):
                if hop >= max_redirects:
                    raise ValueError(f"Exceeded maximum redirect limit ({max_redirects}).")
                current_url = urljoin(current_url, resp.headers["location"])
                continue

            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"Response body exceeded maximum allowed size ({max_bytes} bytes).")
                chunks.append(chunk)

            encoding = resp.encoding or "utf-8"
            body_text = b"".join(chunks).decode(encoding, errors="replace")
            return _FetchOutcome(
                allowed=True,
                status_code=resp.status_code,
                content_type=(resp.headers.get("content-type") or "").lower(),
                text=body_text,
                final_url=current_url,
            )

    raise ValueError(f"Exceeded maximum redirect limit ({max_redirects}).")


async def extract_open_article_text(
    url: str,
    client: httpx.AsyncClient,
    robots_cache: RobotsCache,
    user_agent: str,
    per_domain_delay: float = 0.25,
) -> str:
    """Politely extract plain text from an open, non-paywalled HTML page.

    Strictly honors SSRF rules, robots.txt on every redirect hop, 5MB cap, and gracefully
    returns '' on 401/402/403/429/timeout. Never attempts to bypass paywalls or WAFs.
    """
    try:
        outcome = await _safe_stream_get(
            url=url,
            client=client,
            robots_cache=robots_cache,
            user_agent=user_agent,
            per_domain_delay=per_domain_delay,
        )
    except (httpx.HTTPError, ValueError):
        return ""

    if not outcome.allowed or outcome.status_code != 200:
        return ""

    if outcome.content_type and "html" not in outcome.content_type and "text" not in outcome.content_type:
        return ""

    page_html = outcome.text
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


@dataclass
class _SourceCrawlResult:
    source_id: int
    source_name: str
    source_language: str
    status_text: str
    error: str | None
    entries: list[dict[str, Any]]


async def crawl_pack_sources(
    db: AsyncSession,
    pack_id: str,
    settings: Settings | None = None,
    http_client: httpx.AsyncClient | None = None,
    robots_cache: RobotsCache | None = None,
    per_domain_delay: float = 0.25,
) -> dict[str, Any]:
    """Concurrently fetch enabled NewsSource feeds across distinct hosts and deduplicate articles."""
    cfg = settings or get_settings()
    cache = robots_cache or _SHARED_ROBOTS_CACHE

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

    recent_cutoff = datetime.now(UTC) - timedelta(days=7)
    existing_titles_res = await db.execute(
        select(NewsArticle.title)
        .where(NewsArticle.pack_id == pack_id, NewsArticle.fetched_at >= recent_cutoff)
        .order_by(NewsArticle.fetched_at.desc())
        .limit(500)
    )
    seen_title_sigs: list[tuple[set[str], int]] = []
    for title_str in existing_titles_res.scalars().all():
        toks = normalize_title_tokens(title_str)
        if toks:
            seen_title_sigs.append((toks, compute_title_simhash(toks)))

    # Snapshot read-only source attributes for safe concurrent network tasks
    source_snapshots = [
        (s.id, s.name, s.url, s.language) for s in sources
    ]
    sources_by_id = {s.id: s for s in sources}

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        verify=certifi.where(),
        timeout=cfg.crawler_timeout_seconds,
        headers={"User-Agent": cfg.crawler_user_agent},
        follow_redirects=False,
    )

    global_sem = asyncio.Semaphore(_GLOBAL_CONCURRENCY)
    host_sems: dict[str, asyncio.Semaphore] = {}

    def _host_sem(url: str) -> asyncio.Semaphore:
        host = urlparse(url).netloc.lower() or "default"
        sem = host_sems.get(host)
        if sem is None:
            sem = asyncio.Semaphore(1)
            host_sems[host] = sem
        return sem

    # Snapshot immutable seen_hashes so workers skip already-stored URLs before fulltext fetch
    existing_hashes_snapshot = frozenset(seen_hashes)

    async def _crawl_one(
        source_id: int,
        source_name: str,
        source_url: str,
        source_language: str,
    ) -> _SourceCrawlResult:
        async with global_sem:
            async with _host_sem(source_url):
                try:
                    outcome = await _safe_stream_get(
                        url=source_url,
                        client=client,
                        robots_cache=cache,
                        user_agent=cfg.crawler_user_agent,
                        per_domain_delay=per_domain_delay,
                    )
                    if not outcome.allowed:
                        return _SourceCrawlResult(
                            source_id=source_id,
                            source_name=source_name,
                            source_language=source_language,
                            status_text="skipped: disallowed by robots.txt",
                            error=None,
                            entries=[],
                        )
                    if outcome.status_code >= 400:
                        return _SourceCrawlResult(
                            source_id=source_id,
                            source_name=source_name,
                            source_language=source_language,
                            status_text=f"http_{outcome.status_code}",
                            error=f"{source_name}: HTTP {outcome.status_code}",
                            entries=[],
                        )

                    parsed_entries = await asyncio.to_thread(
                        parse_feed_entries,
                        outcome.text,
                        cfg.crawler_max_articles_per_source,
                    )

                    enriched_entries: list[dict[str, Any]] = []
                    for entry in parsed_entries:
                        if entry["url_hash"] in existing_hashes_snapshot:
                            continue
                        extracted = ""
                        if cfg.crawler_fetch_fulltext:
                            extracted = await extract_open_article_text(
                                url=entry["url"],
                                client=client,
                                robots_cache=cache,
                                user_agent=cfg.crawler_user_agent,
                                per_domain_delay=per_domain_delay,
                            )
                        enriched_entries.append({**entry, "extracted_text": extracted})

                    return _SourceCrawlResult(
                        source_id=source_id,
                        source_name=source_name,
                        source_language=source_language,
                        status_text="ok",
                        error=None,
                        entries=enriched_entries,
                    )
                except Exception as exc:  # noqa: BLE001
                    err_excerpt = str(exc)[:160]
                    return _SourceCrawlResult(
                        source_id=source_id,
                        source_name=source_name,
                        source_language=source_language,
                        status_text=f"error: {err_excerpt}",
                        error=f"{source_name}: {err_excerpt}",
                        entries=[],
                    )

    try:
        crawl_results = await asyncio.gather(
            *[
                _crawl_one(sid, sname, surl, slang)
                for sid, sname, surl, slang in source_snapshots
            ]
        )
    finally:
        if owns_client:
            await client.aclose()

    total_new = 0
    errors: list[str] = []

    # Sequentially apply DB mutations and cross-source URL + title-similarity deduplication
    for res in crawl_results:
        source = sources_by_id[res.source_id]
        source.last_fetched_at = utcnow()
        if res.error is not None:
            source.last_status = res.status_text
            errors.append(res.error)
            continue
        if res.status_text != "ok":
            source.last_status = res.status_text
            continue

        source_new = 0
        for entry in res.entries:
            url_hash = entry["url_hash"]
            if url_hash in seen_hashes:
                continue

            cand_tokens = normalize_title_tokens(entry["title"])
            cand_simhash = compute_title_simhash(cand_tokens)
            if cand_tokens and any(
                _token_sets_are_similar(cand_tokens, cand_simhash, prev_toks, prev_hash)
                for prev_toks, prev_hash in seen_title_sigs
            ):
                continue

            seen_hashes.add(url_hash)
            if cand_tokens:
                seen_title_sigs.append((cand_tokens, cand_simhash))

            article = NewsArticle(
                pack_id=pack_id,
                source_id=source.id,
                url_hash=url_hash,
                url=entry["url"],
                title=entry["title"],
                summary=entry["summary"],
                extracted_text=entry.get("extracted_text", ""),
                language=res.source_language,
                published_at=entry["published_at"],
            )
            db.add(article)
            source_new += 1
            total_new += 1

        source.last_status = f"ok ({source_new} new)"

    await db.commit()
    return {
        "sources_checked": len(sources),
        "fetched_articles": total_new,
        "errors": errors,
    }
