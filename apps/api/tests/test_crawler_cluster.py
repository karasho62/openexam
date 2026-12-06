"""Unit tests for robots.txt compliance, polite RSS fetching, SHA-256 dedup, and clustering."""

from __future__ import annotations

import ipaddress
import json
from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.crawler.clusterer import cluster_recent_articles
from app.crawler.fetcher import compute_url_hash, crawl_pack_sources
from app.crawler.robots import RobotsCache
from app.db.models import (
    LLMProviderConfig,
    LLMRoutingConfig,
    NewsArticle,
    NewsSource,
    PolicyCluster,
)
from app.llm.providers import BaseLLMProvider
from app.llm.router import LLMRouter
from app.llm.types import LLMProviderError, LLMRequest, LLMResponse
from app.packs.base import ExamPack, PromptSpec, SourceSeed, TensionArchetype, VerificationReport

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>HK Policy Feed</title>
    <link>https://news.example.hk</link>
    <item>
      <title>政務司討論網約車規管框架與的士業轉型</title>
      <link>https://news.example.hk/open/ride-hailing</link>
      <description>政府提出分階段規管網約車平台，同時檢視的士牌照制度。</description>
      <pubDate>Fri, 05 Dec 2026 08:00:00 GMT</pubDate>
    </item>
    <item>
      <title>公營醫療收費檢討惹社會討論</title>
      <link>https://news.example.hk/paywall/healthcare-fees</link>
      <description>醫務衞生局建議檢視急症室及專科門診資助比例。</description>
      <pubDate>Fri, 05 Dec 2026 09:30:00 GMT</pubDate>
    </item>
    <item>
      <title>Restricted Private Bulletin</title>
      <link>https://news.example.hk/private/secret</link>
      <description>Summary only from RSS feed.</description>
      <pubDate>Fri, 05 Dec 2026 10:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""

OPEN_HTML = """<!DOCTYPE html>
<html>
  <head><title>網約車規管</title></head>
  <body>
    <article>
      <h1>政務司討論網約車規管框架與的士業轉型</h1>
      <p>運輸及物流局今日公布最新研究報告，建議為網約車平台引入發牌制度，要求平台公司購買第三者責任保險並公開抽佣機制，同時探討設立的士車隊轉型支援基金，以平衡市民出行選擇與傳統從業員生計。</p>
    </article>
  </body>
</html>
"""


class _StubPack(ExamPack):
    pack_id = "hk-jre"
    name = "Stub JRE Pack"
    description = "Minimal stub pack for crawler/clusterer unit tests"
    version = "0.1.0"
    languages = ["zh-HK", "en"]
    modes = ["realistic", "foundation"]

    def get_default_sources(self) -> list[SourceSeed]:
        return []

    def get_taxonomy(self) -> list[TensionArchetype]:
        return [
            TensionArchetype(
                id="tech_new_economy",
                name_zh="科技與新經濟監管",
                name_en="Tech & New Economy",
                tension="創新效率 vs 從業員生計",
                values="efficiency vs livelihood",
                common_pitfall="ignoring transition cost",
            ),
            TensionArchetype(
                id="welfare_distribution",
                name_zh="民生與福利分配",
                name_en="Welfare & Distribution",
                tension="公平 vs 效率",
                values="equity vs fiscal sustainability",
                common_pitfall="denominator mix",
            ),
        ]

    def build_cluster_prompt(self, articles: list[dict[str, Any]], as_of_date: str) -> PromptSpec:
        return PromptSpec(
            system_prompt="Cluster HK policy news into exam-worthy JSON clusters.",
            user_prompt=json.dumps({"as_of_date": as_of_date, "articles": articles}, ensure_ascii=False),
            stage="fast_screen",
        )

    def build_blueprint_prompt(self, *args: Any, **kwargs: Any) -> PromptSpec:
        raise NotImplementedError

    def build_paper_prompt(self, *args: Any, **kwargs: Any) -> PromptSpec:
        raise NotImplementedError

    def verify_paper(self, paper_json: dict[str, Any], difficulty_mode: str) -> VerificationReport:
        raise NotImplementedError

    def build_answer_key_prompt(self, *args: Any, **kwargs: Any) -> PromptSpec:
        raise NotImplementedError

    def build_grading_prompt(self, *args: Any, **kwargs: Any) -> PromptSpec:
        raise NotImplementedError

    def compute_deterministic_essay_metrics(self, question_key: str, essay_text: str) -> dict[str, Any]:
        return {}

    def render_pdf_html(self, *args: Any, **kwargs: Any) -> str:
        return ""


class _StaticClusterProvider(BaseLLMProvider):
    def __init__(self, payload: dict[str, Any] | Exception) -> None:
        self.payload = payload

    async def complete(self, request: LLMRequest) -> LLMResponse:
        if isinstance(self.payload, Exception):
            raise self.payload
        return LLMResponse(
            content=json.dumps(self.payload, ensure_ascii=False),
            prompt_tokens=100,
            completion_tokens=80,
            latency_ms=5,
            model="test-model",
            provider_name="static",
        )


@pytest.mark.asyncio
async def test_robots_cache_parses_rules_and_caches_per_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )
    robots_hits = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal robots_hits
        if request.url.path == "/robots.txt":
            robots_hits += 1
            if request.url.host == "open.example.hk":
                return httpx.Response(200, text="User-agent: *\nDisallow: /private/\nAllow: /\n")
            if request.url.host == "missing.example.hk":
                return httpx.Response(404, text="Not found")
            if request.url.host == "blocked.example.hk":
                return httpx.Response(403, text="Forbidden")
        return httpx.Response(200, text="ok")

    cache = RobotsCache()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await cache.can_fetch("https://open.example.hk/rss.xml", "OpenExamBot", client) is True
        assert await cache.can_fetch("https://open.example.hk/private/item", "OpenExamBot", client) is False
        # Cached on second host lookup (only 1 fetch for open.example.hk)
        assert robots_hits == 1

        assert await cache.can_fetch("https://missing.example.hk/feed", "OpenExamBot", client) is True
        assert await cache.can_fetch("https://blocked.example.hk/feed", "OpenExamBot", client) is False


@pytest.mark.asyncio
async def test_crawl_pack_sources_dedup_and_graceful_fallback(
    db_session: AsyncSession, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )
    source = NewsSource(
        pack_id="hk-jre",
        name="Test HK Feed",
        url="https://news.example.hk/rss.xml",
        source_type="rss",
        language="zh-HK",
        category="public",
        is_enabled=True,
    )
    db_session.add(source)
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        if path == "/rss.xml":
            return httpx.Response(200, text=SAMPLE_RSS)
        if path == "/open/ride-hailing":
            return httpx.Response(200, text=OPEN_HTML)
        if path == "/paywall/healthcare-fees":
            return httpx.Response(403, text="Subscription required")
        if path == "/private/secret":
            raise AssertionError("Crawler must respect robots.txt and never fetch /private/secret")
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        first_run = await crawl_pack_sources(
            db_session,
            pack_id="hk-jre",
            settings=test_settings,
            http_client=client,
            per_domain_delay=0.0,
        )
        assert first_run["fetched_articles"] == 3
        assert first_run["sources_checked"] == 1

        # Second run deduplicates all 3 URLs via SHA-256 url_hash
        second_run = await crawl_pack_sources(
            db_session,
            pack_id="hk-jre",
            settings=test_settings,
            http_client=client,
            per_domain_delay=0.0,
        )
        assert second_run["fetched_articles"] == 0

    articles = (await db_session.execute(select(NewsArticle))).scalars().all()
    assert len(articles) == 3

    by_url = {a.url: a for a in articles}
    open_art = by_url["https://news.example.hk/open/ride-hailing"]
    assert open_art.url_hash == compute_url_hash(open_art.url)
    assert "運輸及物流局" in open_art.extracted_text

    paywall_art = by_url["https://news.example.hk/paywall/healthcare-fees"]
    assert paywall_art.extracted_text == ""
    assert "醫務衞生局" in paywall_art.summary

    private_art = by_url["https://news.example.hk/private/secret"]
    assert private_art.extracted_text == ""
    assert "Summary only" in private_art.summary


@pytest.mark.asyncio
async def test_cluster_recent_articles_with_llm_and_fallback(
    db_session: AsyncSession, test_settings: Settings
) -> None:
    provider_row = LLMProviderConfig(
        name="Mock Local",
        provider_type="mock",
        models_json=["mock-jre-v1"],
        is_enabled=True,
    )
    db_session.add(provider_row)
    await db_session.flush()
    db_session.add(
        LLMRoutingConfig(
            stage="fast_screen",
            provider_id=provider_row.id,
            model_name="mock-jre-v1",
            temperature=0.2,
            max_tokens=2048,
        )
    )
    a1 = NewsArticle(
        pack_id="hk-jre",
        url_hash=compute_url_hash("https://example.hk/1"),
        url="https://example.hk/1",
        title="網約車規管與的士牌照制度檢討",
        summary="討論網約車平台發牌及的士車隊改革。",
        language="zh-HK",
    )
    a2 = NewsArticle(
        pack_id="hk-jre",
        url_hash=compute_url_hash("https://example.hk/2"),
        url="https://example.hk/2",
        title="公營醫療收費與弱勢社群安全網",
        summary="探討急症室收費調整與醫療資源可持續性。",
        language="zh-HK",
    )
    db_session.add_all([a1, a2])
    await db_session.commit()

    pack = _StubPack()

    # 1. LLM clustering path
    llm_payload = {
        "clusters": [
            {
                "title_zh": "網約車平台規管與傳統的士業轉型",
                "title_en": "Ride-Hailing Regulation and Taxi Industry Transition",
                "tension_archetype": "tech_new_economy",
                "policy_summary": "權衡點對點出行便利與傳統的士業生計保障。",
                "stakeholders": ["市民乘客", "的士車主及司機", "網約車平台", "運輸及物流局"],
                "source_article_ids": [a1.id],
                "score": 92,
            }
        ]
    }
    router = LLMRouter(
        db_session,
        settings=test_settings,
        provider_override=_StaticClusterProvider(llm_payload),
    )
    clusters = await cluster_recent_articles(
        db_session,
        pack=pack,
        llm_router=router,
        as_of_date=date(2026, 12, 6),
    )
    assert len(clusters) == 1
    assert clusters[0].tension_archetype == "tech_new_economy"
    assert clusters[0].score == 92
    assert clusters[0].source_article_ids_json == [a1.id]

    # 2. Deterministic fallback when LLM fails on remaining unclustered article (a2)
    failing_router = LLMRouter(
        db_session,
        settings=test_settings,
        provider_override=_StaticClusterProvider(LLMProviderError("simulated failure")),
    )
    fallback_clusters = await cluster_recent_articles(
        db_session,
        pack=pack,
        llm_router=failing_router,
        as_of_date=date(2026, 12, 6),
    )
    assert len(fallback_clusters) == 1
    assert fallback_clusters[0].source_article_ids_json == [a2.id]
    assert fallback_clusters[0].tension_archetype in {"tech_new_economy", "welfare_distribution"}

    all_saved = (await db_session.execute(select(PolicyCluster))).scalars().all()
    assert len(all_saved) == 2


@pytest.mark.asyncio
async def test_crawler_blocks_ssrf_redirect_and_oversized_body_and_enforces_hop_limit(
    db_session: AsyncSession, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )
    src_ssrf = NewsSource(
        pack_id="hk-jre",
        name="Redirect SSRF Feed",
        url="https://redirect-evil.example.hk/rss.xml",
        source_type="rss",
        language="en",
        category="media",
        is_enabled=True,
    )
    src_loop = NewsSource(
        pack_id="hk-jre",
        name="Redirect Loop Feed",
        url="https://redirect-loop.example.hk/rss.xml",
        source_type="rss",
        language="en",
        category="media",
        is_enabled=True,
    )
    src_huge = NewsSource(
        pack_id="hk-jre",
        name="Oversized Feed",
        url="https://huge.example.hk/rss.xml",
        source_type="rss",
        language="en",
        category="media",
        is_enabled=True,
    )
    db_session.add_all([src_ssrf, src_loop, src_huge])
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if request.url.host == "redirect-evil.example.hk":
            return httpx.Response(
                302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}
            )
        if request.url.host == "169.254.169.254":
            raise AssertionError("Crawler MUST NEVER follow redirect to link-local metadata IP")
        if request.url.host == "redirect-loop.example.hk":
            return httpx.Response(302, headers={"Location": "https://redirect-loop.example.hk/rss.xml"})
        if request.url.host == "huge.example.hk":
            return httpx.Response(200, content=b"A" * (5 * 1024 * 1024 + 64))
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False
    ) as client:
        res = await crawl_pack_sources(
            db_session,
            pack_id="hk-jre",
            settings=test_settings,
            http_client=client,
            robots_cache=RobotsCache(),
            per_domain_delay=0.0,
        )

    assert res["fetched_articles"] == 0
    assert len(res["errors"]) == 3


@pytest.mark.asyncio
async def test_crawler_deduplicates_syndicated_similar_titles_and_scopes_url_hash_per_pack(
    db_session: AsyncSession, test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.crawler.fetcher import titles_are_similar

    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )

    assert titles_are_similar(
        "政務司討論網約車規管框架與的士業轉型 - RTHK",
        "政務司討論網約車規管框架與的士業轉型 | 明報",
    )
    assert titles_are_similar(
        "Hong Kong government unveils smart off-peak freight corridor pilot",
        "Hong Kong Government Unveils Smart Off-Peak Freight Corridor Pilot - SCMP",
    )
    assert not titles_are_similar(
        "政務司討論網約車規管框架與的士業轉型",
        "公營醫療急症室收費檢討與安全網改革",
    )

    rss_a = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Feed A</title>
      <item>
        <title>政府宣布檢討公營醫療急症室收費及安全網機制 - RTHK</title>
        <link>https://host-a.example.hk/news/1001</link>
        <description>醫務衞生局交代檢討細節。</description>
      </item>
    </channel></rss>"""

    rss_b = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Feed B</title>
      <item>
        <title>政府宣布檢討公營醫療急症室收費及安全網機制 | 明報</title>
        <link>https://host-b.example.hk/article/9999</link>
        <description>相同新聞經另一傳媒轉載。</description>
      </item>
    </channel></rss>"""

    s1 = NewsSource(
        pack_id="hk-jre",
        name="Host A",
        url="https://host-a.example.hk/rss.xml",
        source_type="rss",
        language="zh-HK",
        category="public",
        is_enabled=True,
    )
    s2 = NewsSource(
        pack_id="hk-jre",
        name="Host B",
        url="https://host-b.example.hk/rss.xml",
        source_type="rss",
        language="zh-HK",
        category="media",
        is_enabled=True,
    )
    db_session.add_all([s1, s2])
    await db_session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 0\nAllow: /\n")
        if request.url.host == "host-a.example.hk" and request.url.path == "/rss.xml":
            return httpx.Response(200, text=rss_a)
        if request.url.host == "host-b.example.hk" and request.url.path == "/rss.xml":
            return httpx.Response(200, text=rss_b)
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False
    ) as client:
        res = await crawl_pack_sources(
            db_session,
            pack_id="hk-jre",
            settings=test_settings,
            http_client=client,
            robots_cache=RobotsCache(),
            per_domain_delay=0.0,
        )

    # Syndicated duplicate title across distinct URLs/hosts must be deduplicated -> only 1 inserted
    assert res["fetched_articles"] == 1

    # Same url_hash in a DIFFERENT pack_id must be allowed (pack-scoped unique constraint)
    other_pack_article = NewsArticle(
        pack_id="cn-shenlun",
        url_hash=compute_url_hash("https://host-a.example.hk/news/1001"),
        url="https://host-a.example.hk/news/1001",
        title="Cross-pack same URL",
        summary="Allowed in another pack",
        language="zh-HK",
    )
    db_session.add(other_pack_article)
    await db_session.commit()


@pytest.mark.asyncio
async def test_robots_cache_honors_crawl_delay_and_sqlite_pragmas(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy import text

    monkeypatch.setattr(
        "app.security_net._resolve_host_ips",
        lambda host, port: [ipaddress.ip_address("93.184.216.34")],
    )

    # Verify SQLite PRAGMA foreign_keys=ON & journal_mode=wal
    fk_val = (await db_session.execute(text("PRAGMA foreign_keys"))).scalar_one()
    jm_val = str((await db_session.execute(text("PRAGMA journal_mode"))).scalar_one()).lower()
    assert fk_val == 1
    assert jm_val == "wal"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 2\nAllow: /\n")
        return httpx.Response(200, text="ok")

    cache = RobotsCache()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await cache.can_fetch("https://slow.example.hk/feed.xml", "OpenExamBot", client) is True
        assert cache.get_crawl_delay("https://slow.example.hk/feed.xml", "OpenExamBot") == 2.0
