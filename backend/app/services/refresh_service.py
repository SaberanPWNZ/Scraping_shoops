import logging
import random
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from html import escape

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications.telegram import send_admins
from app.services.refresh_history import reset_record
from app.services.scrape_progress import RefreshState, ScrapeProgress
from app.services.scrape_queue import ScrapeQueue
from app.services.scraping.rate_limiter import domain_of

logger = logging.getLogger(__name__)


def spread_schedule(jobs: list, window: int) -> list:
    # Round-robin over domains, so one shop's links never queue back to back.
    by_domain = defaultdict(list)
    for kind, obj_id, url in jobs:
        by_domain[domain_of(url)].append((kind, obj_id))
    queues = list(by_domain.values())
    random.shuffle(queues)

    ordered = []
    while queues:
        for queue in list(queues):
            ordered.append(queue.pop(0))
            if not queue:
                queues.remove(queue)

    if not ordered:
        return []
    step = window / len(ordered)
    return [
        (kind, obj_id, i * step + random.uniform(0, step))
        for i, (kind, obj_id) in enumerate(ordered)
    ]


class RefreshAllService:
    def __init__(
        self,
        queue: ScrapeQueue,
        progress: ScrapeProgress | None = None,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
        notify_admins: Callable[[str], Awaitable[None]] = send_admins,
        clock: Callable[[], float] = time.time,
    ):
        self._queue = queue
        self._progress = progress or ScrapeProgress()
        self._uow_factory = uow_factory
        self._notify_admins = notify_admins
        self._clock = clock

    async def run(self, task_id: int = 0) -> None:
        previous = self._progress.refresh_progress()
        if previous.overdue(self._clock(), settings.REFRESH_MAX_RUN_SECONDS):
            await self._reset_overdue(previous)
        elif previous.unfinished:
            await self.skip(task_id, previous.describe())
            return
        try:
            async with self._uow_factory() as uow:
                link_rows = await self._due_links(uow)
        except Exception as exc:
            logger.error("refresh all: DB query failed: %s", exc)
            await self._notify_admins(
                f"❌ <b>Не вдалось запустити масове оновлення</b>\nПомилка: {escape(str(exc))}"
            )
            await self.fail(task_id, "Не вдалось отримати посилання з бази даних")
            return

        jobs = [(self._queue.link, link_id, url) for link_id, url in link_rows]

        run_id = self._progress.start(len(jobs), scheduled_refresh=True)
        for enqueue, obj_id, countdown in spread_schedule(jobs, settings.SCRAPE_SPREAD_SECONDS):
            enqueue(obj_id, run_id=run_id, countdown=countdown)

        logger.info(
            "refresh all: queued %s partner links over %ss",
            len(link_rows),
            settings.SCRAPE_SPREAD_SECONDS,
        )
        if task_id:
            await self._finish_task(task_id, "completed", queued=len(jobs))

    async def _due_links(self, uow) -> list[tuple[int, str]]:
        hours = settings.SCRAPE_STABLE_INTERVAL_HOURS
        if not hours:
            return await uow.links.active_ids_and_urls()
        now = datetime.fromtimestamp(self._clock(), UTC)
        # Runs are hourly: picking a link up one run early keeps its cadence at `hours`.
        return await uow.links.due_ids_and_urls(
            changed_since=now - timedelta(days=settings.SCRAPE_STABLE_AFTER_DAYS),
            attempted_before=now - timedelta(hours=hours - 1),
        )

    async def skip(self, task_id: int, reason: str) -> None:
        logger.info("refresh all: skipped — %s", reason)
        if task_id:
            await self._finish_task(task_id, "skipped", error=reason)
        skips = self._progress.record_refresh_skip()
        if skips == settings.REFRESH_SKIP_ALERT_AFTER:
            await self._notify_admins(
                f"⚠️ <b>Планове оновлення цін пропущено поспіль: {skips}</b>\n"
                f"{escape(reason)}\n"
                "Ймовірно, завис воркер Celery або втрачено задачі парсингу."
            )

    async def fail(self, task_id: int, reason: str) -> None:
        if task_id:
            await self._finish_task(task_id, "failed", error=reason)

    async def _reset_overdue(self, previous: RefreshState) -> None:
        self._progress.abandon_refresh()
        minutes = int(self._clock() - previous.started_at) // 60
        logger.warning(
            "refresh all: reset a run stuck for %s min at %s/%s",
            minutes,
            previous.done,
            previous.total,
        )
        await self._notify_admins(
            f"⚠️ <b>Завислий запуск оновлення цін скинуто автоматично</b>\n"
            f"Тривав {minutes} хв, оброблено {previous.done} / {previous.total}.\n"
            "Ймовірно, завис воркер Celery або втрачено задачі парсингу."
        )
        try:
            async with self._uow_factory() as uow:
                uow.tasks.add(
                    reset_record(
                        previous, "Скинуто автоматично", datetime.fromtimestamp(self._clock(), UTC)
                    )
                )
                await uow.commit()
        except Exception as exc:
            logger.warning("refresh all: failed to record the reset: %s", exc)

    async def _finish_task(
        self, task_id: int, status: str, queued: int = 0, error: str | None = None
    ) -> None:
        try:
            async with self._uow_factory() as uow:
                task = await uow.tasks.get_by_id(task_id)
                if task:
                    task.status = status
                    task.items_found = queued
                    task.error_message = error
                    task.completed_at = datetime.now(UTC)
                    await uow.commit()
        except Exception as exc:
            logger.warning("refresh all: failed to update ScrapingTask %s: %s", task_id, exc)
