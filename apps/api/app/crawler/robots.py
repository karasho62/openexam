"""Per-domain robots.txt cache with per-host locking, Crawl-delay support, and SSRF safety."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.security_net import validate_outbound_url

_MAX_ROBOTS_BYTES = 512 * 1024
_MAX_ROBOTS_REDIRECTS = 3
_MAX_CRAWL_DELAY_SECONDS = 10.0


@dataclass
class _CachedRobots:
    parser: RobotFileParser | None
    allow_all: bool
    disallow_all: bool
    expires_at: float


class RobotsCache:
    """In-memory per-origin robots.txt parser with TTL caching and per-host locking."""

    def __init__(self, ttl_seconds: float = 3600.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, _CachedRobots] = {}
        self._last_request_by_host: dict[str, float] = {}
        self._host_locks: dict[str, asyncio.Lock] = {}

    def _get_host_lock(self, key: str) -> asyncio.Lock:
        lock = self._host_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._host_locks[key] = lock
        return lock

    def get_crawl_delay(self, url: str, user_agent: str = "*") -> float | None:
        """Return cached robots.txt Crawl-delay for the URL's origin (capped), if declared."""
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return None
        origin = f"{parsed.scheme}://{parsed.netloc}"
        cached = self._cache.get(origin)
        if cached is None or cached.parser is None:
            return None
        try:
            delay = cached.parser.crawl_delay(user_agent or "*")
        except Exception:  # noqa: BLE001
            return None
        if delay is None:
            return None
        try:
            val = float(delay)
        except (TypeError, ValueError):
            return None
        if val < 0:
            return None
        return min(val, _MAX_CRAWL_DELAY_SECONDS)

    async def wait_for_host(
        self,
        url: str,
        min_delay_seconds: float,
        user_agent: str = "*",
    ) -> None:
        """Apply a polite minimum spacing (honoring Crawl-delay) between requests to the same host."""
        host = urlparse(url).netloc.lower()
        if not host:
            return
        robots_delay = self.get_crawl_delay(url, user_agent) or 0.0
        effective_delay = max(min_delay_seconds, robots_delay)
        if effective_delay <= 0:
            return

        async with self._get_host_lock(f"rate:{host}"):
            now = time.monotonic()
            last = self._last_request_by_host.get(host)
            if last is not None:
                wait = effective_delay - (now - last)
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
        try:
            validate_outbound_url(url, require_https=False, allow_private=False)
        except ValueError:
            return False

        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        now = time.monotonic()

        cached = self._cache.get(origin)
        if cached is None or cached.expires_at <= now:
            async with self._get_host_lock(f"robots:{origin}"):
                cached = self._cache.get(origin)
                if cached is None or cached.expires_at <= time.monotonic():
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
        current_url = robots_url

        status_code = 0
        body_text = ""

        try:
            for hop in range(_MAX_ROBOTS_REDIRECTS + 1):
                validate_outbound_url(current_url, require_https=False, allow_private=False)
                async with client.stream("GET", current_url, follow_redirects=False) as resp:
                    status_code = resp.status_code
                    if status_code in {301, 302, 303, 307, 308} and resp.headers.get("location"):
                        if hop == _MAX_ROBOTS_REDIRECTS:
                            return _CachedRobots(
                                parser=None,
                                allow_all=False,
                                disallow_all=True,
                                expires_at=expires_at,
                            )
                        current_url = urljoin(current_url, resp.headers["location"])
                        continue

                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in resp.aiter_bytes():
                        total += len(chunk)
                        if total > _MAX_ROBOTS_BYTES:
                            break
                        chunks.append(chunk)
                    encoding = resp.encoding or "utf-8"
                    body_text = b"".join(chunks).decode(encoding, errors="replace")
                    break
        except (httpx.HTTPError, ValueError):
            # Conservative fallback on transient failure or blocked redirect
            return _CachedRobots(
                parser=None, allow_all=False, disallow_all=True, expires_at=expires_at
            )

        if status_code in (404, 410):
            return _CachedRobots(
                parser=None, allow_all=True, disallow_all=False, expires_at=expires_at
            )
        if status_code in (401, 403) or status_code >= 400 or status_code == 0:
            return _CachedRobots(
                parser=None, allow_all=False, disallow_all=True, expires_at=expires_at
            )

        rp = RobotFileParser()
        rp.set_url(current_url)
        rp.parse(body_text.splitlines())
        return _CachedRobots(
            parser=rp, allow_all=False, disallow_all=False, expires_at=expires_at
        )
