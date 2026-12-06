"""Per-domain robots.txt cache and polite host rate limiter."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx


@dataclass
class _CachedRobots:
    parser: RobotFileParser | None
    allow_all: bool
    disallow_all: bool
    expires_at: float


class RobotsCache:
    """In-memory per-origin robots.txt parser with TTL caching."""

    def __init__(self, ttl_seconds: float = 3600.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, _CachedRobots] = {}
        self._last_request_by_host: dict[str, float] = {}

    async def wait_for_host(self, url: str, min_delay_seconds: float) -> None:
        """Apply a polite minimum spacing between consecutive requests to the same host."""
        if min_delay_seconds <= 0:
            return
        host = urlparse(url).netloc.lower()
        if not host:
            return
        now = time.monotonic()
        last = self._last_request_by_host.get(host)
        if last is not None:
            wait = min_delay_seconds - (now - last)
            if wait > 0:
                await asyncio.sleep(wait)
        self._last_request_by_host[host] = time.monotonic()

    async def can_fetch(
        self,
        url: str,
        user_agent: str,
        client: httpx.AsyncClient,
    ) -> bool:
        """Check whether robots.txt permits fetching the given URL."""
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        now = time.monotonic()

        cached = self._cache.get(origin)
        if cached is None or cached.expires_at <= now:
            cached = await self._fetch_robots(origin, client)
            self._cache[origin] = cached

        if cached.disallow_all:
            return False
        if cached.allow_all or cached.parser is None:
            return True
        return cached.parser.can_fetch(user_agent or "*", url)

    async def _fetch_robots(
        self,
        origin: str,
        client: httpx.AsyncClient,
    ) -> _CachedRobots:
        robots_url = f"{origin}/robots.txt"
        expires_at = time.monotonic() + self.ttl_seconds
        try:
            resp = await client.get(robots_url)
        except httpx.HTTPError:
            # Conservative fallback on transient failure: avoid scraping unknown targets
            return _CachedRobots(
                parser=None, allow_all=False, disallow_all=True, expires_at=expires_at
            )

        if resp.status_code in (404, 410):
            return _CachedRobots(
                parser=None, allow_all=True, disallow_all=False, expires_at=expires_at
            )
        if resp.status_code in (401, 403):
            return _CachedRobots(
                parser=None, allow_all=False, disallow_all=True, expires_at=expires_at
            )
        if resp.status_code >= 400:
            return _CachedRobots(
                parser=None, allow_all=False, disallow_all=True, expires_at=expires_at
            )

        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.parse(resp.text.splitlines())
        return _CachedRobots(
            parser=rp, allow_all=False, disallow_all=False, expires_at=expires_at
        )
