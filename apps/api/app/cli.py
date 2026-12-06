"""CLI entrypoint for OpenExam background crawl and daily paper generation jobs.

Usage:
    python -m app.cli crawl --pack hk-jre
    python -m app.cli generate-daily --pack hk-jre --count 2
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from typing import Any

from app.bootstrap import bootstrap_application
from app.config import get_settings
from app.crawler.clusterer import cluster_recent_articles
from app.crawler.fetcher import crawl_pack_sources
from app.db.base import get_engine, get_session_factory, init_engine
from app.llm.router import LLMRouter
from app.packs.registry import registry
from app.pipeline.orchestrator import run_daily_batch


async def _cmd_crawl(pack_id: str, run_cluster: bool) -> dict[str, Any]:
    settings = get_settings()
    init_engine(settings)
    await bootstrap_application(settings=settings)
    pack = registry.get(pack_id)

    factory = get_session_factory()
    async with factory() as db:
        crawl_res = await crawl_pack_sources(db, pack_id=pack.pack_id, settings=settings)
        created_clusters = 0
        if run_cluster:
            router = LLMRouter(db, settings=settings)
            clusters = await cluster_recent_articles(db=db, pack=pack, llm_router=router)
            created_clusters = len(clusters)

    await get_engine().dispose()
    return {
        "command": "crawl",
        "pack_id": pack_id,
        "fetched_articles": crawl_res.get("fetched_articles", 0),
        "sources_checked": crawl_res.get("sources_checked", 0),
        "created_clusters": created_clusters,
        "errors": crawl_res.get("errors", []),
    }


async def _cmd_generate_daily(
    pack_id: str,
    count: int | None,
    mode: str | None,
    run_crawl: bool,
) -> dict[str, Any]:
    settings = get_settings()
    init_engine(settings)
    await bootstrap_application(settings=settings)
    pack = registry.get(pack_id)

    factory = get_session_factory()
    async with factory() as db:
        router = LLMRouter(db, settings=settings)
        job, papers = await run_daily_batch(
            db=db,
            pack=pack,
            llm_router=router,
            paper_count=count,
            difficulty_mode=mode,
            run_crawl=run_crawl,
        )

    await get_engine().dispose()
    return {
        "command": "generate-daily",
        "pack_id": pack_id,
        "job_id": job.id,
        "status": job.status,
        "generated_papers": [
            {
                "id": p.id,
                "paper_code": p.paper_code,
                "title_zh": p.title_zh,
                "difficulty_mode": p.difficulty_mode,
            }
            for p in papers
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="OpenExam CLI for polite RSS crawling and daily verified mock paper generation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_crawl = sub.add_parser("crawl", help="Crawl enabled news sources and cluster policy topics.")
    p_crawl.add_argument("--pack", default="hk-jre", help="ExamPack ID (default: hk-jre)")
    p_crawl.add_argument(
        "--no-cluster",
        action="store_true",
        help="Only fetch RSS articles without running policy topic clustering.",
    )

    p_gen = sub.add_parser(
        "generate-daily",
        help="Run the daily batch pipeline to generate verified bilingual mock papers.",
    )
    p_gen.add_argument("--pack", default="hk-jre", help="ExamPack ID (default: hk-jre)")
    p_gen.add_argument(
        "--count",
        type=int,
        default=None,
        help="Number of daily papers to generate (defaults to SchedulerSettings.daily_paper_count).",
    )
    p_gen.add_argument(
        "--mode",
        choices=["realistic", "foundation"],
        default=None,
        help="Difficulty mode override.",
    )
    p_gen.add_argument(
        "--no-crawl",
        action="store_true",
        help="Skip live RSS crawl and generate papers directly from existing clusters/topics.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "crawl":
        output = asyncio.run(_cmd_crawl(pack_id=args.pack, run_cluster=not args.no_cluster))
    elif args.command == "generate-daily":
        output = asyncio.run(
            _cmd_generate_daily(
                pack_id=args.pack,
                count=args.count,
                mode=args.mode,
                run_crawl=not args.no_crawl,
            )
        )
    else:
        parser.error(f"Unknown command: {args.command}")
        return 2

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
