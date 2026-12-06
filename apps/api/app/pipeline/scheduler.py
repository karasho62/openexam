"""APScheduler AsyncIOScheduler manager backed by SchedulerSettings rows."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session_factory
from app.db.models import SchedulerSettings
from app.llm.router import LLMRouter
from app.packs.registry import registry
from app.pipeline.orchestrator import run_daily_batch

logger = logging.getLogger(__name__)


def validate_cron_expr(cron_expr: str, timezone: str = "Asia/Hong_Kong") -> CronTrigger:
    """Parse and validate a standard 5-field crontab expression with timezone."""
    try:
        tz = ZoneInfo(timezone)
    except Exception as exc:
        raise ValueError(f"Invalid timezone '{timezone}': {exc}") from exc
    try:
        return CronTrigger.from_crontab(cron_expr.strip(), timezone=tz)
    except Exception as exc:
        raise ValueError(f"Invalid cron expression '{cron_expr}': {exc}") from exc


async def _run_scheduled_daily_batch(pack_id: str) -> None:
    """APScheduler job entrypoint that runs the daily crawl & paper batch for a pack."""
    factory = get_session_factory()
    async with factory() as db:
        try:
            pack = registry.get(pack_id)
            llm_router = LLMRouter(db)
            job, papers = await run_daily_batch(
                db=db,
                pack=pack,
                llm_router=llm_router,
                run_crawl=True,
            )
            logger.info(
                "Scheduled daily batch finished for %s (job=%s, papers=%d)",
                pack_id,
                job.id,
                len(papers),
            )
        except Exception:  # noqa: BLE001
            logger.exception("Scheduled daily batch failed for pack '%s'", pack_id)


class OpenExamScheduler:
    """Thin wrapper around APScheduler supporting live rescheduling from Admin Console."""

    def __init__(self) -> None:
        self._scheduler: AsyncIOScheduler | None = None

    @property
    def is_running(self) -> bool:
        return self._scheduler is not None and self._scheduler.running

    def start(self) -> None:
        if self._scheduler is None:
            self._scheduler = AsyncIOScheduler()
        if not self._scheduler.running:
            self._scheduler.start()

    def shutdown(self) -> None:
        if self._scheduler is not None and self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self._scheduler = None

    @staticmethod
    def _job_id(pack_id: str) -> str:
        return f"daily_batch:{pack_id}"

    def get_job(self, pack_id: str):  # type: ignore[no-untyped-def]
        if self._scheduler is None:
            return None
        return self._scheduler.get_job(self._job_id(pack_id))

    def reschedule_pack(self, settings_row: SchedulerSettings) -> None:
        """Apply updated SchedulerSettings to the running APScheduler instance."""
        if self._scheduler is None or not self._scheduler.running:
            return

        job_id = self._job_id(settings_row.pack_id)
        if self._scheduler.get_job(job_id) is not None:
            self._scheduler.remove_job(job_id)

        if not settings_row.enabled:
            return

        trigger = validate_cron_expr(settings_row.cron_expr, settings_row.timezone)
        self._scheduler.add_job(
            _run_scheduled_daily_batch,
            trigger=trigger,
            id=job_id,
            kwargs={"pack_id": settings_row.pack_id},
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )

    async def sync_from_db(self, db: AsyncSession) -> None:
        """Register or update scheduled jobs from all persisted SchedulerSettings rows."""
        res = await db.execute(select(SchedulerSettings))
        for row in res.scalars().all():
            try:
                self.reschedule_pack(row)
            except ValueError:
                logger.warning(
                    "Skipping invalid schedule for pack '%s': %s",
                    row.pack_id,
                    row.cron_expr,
                )


scheduler_manager = OpenExamScheduler()
