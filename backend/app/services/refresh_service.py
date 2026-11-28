import logging
import random
from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from html import escape

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications.telegram import send_admins
from app.services.scrape_progress import ScrapeProgress
from app.services.scrape_queue import ScrapeQueue
from app.services.scraping.rate_limiter import domain_of
from app.services.tracked_url_service import url_key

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
    ):
        self._queue = queue
        self._progress = progress or ScrapeProgress()
        self._uow_factory = uow_factory
        self._notify_admins = notify_admins

    async def run(self, task_id: int = 0) -> None:
        try:
            async with self._uow_factory() as uow:
                url_rows = await uow.product_urls.confirmed_ids_and_urls()
                link_rows = await uow.links.active_ids_and_urls()
        except Exception as exc:
            logger.error("refresh all: DB query failed: %s", exc)
            await self._notify_admins(
                f"❌ <b>Не вдалось запустити масове оновлення</b>\nПомилка: {escape(str(exc))}"
            )
            return

        linked = {url_key(url) for _, url in link_rows}
        own_urls = [(url_id, url) for url_id, url in url_rows if url_key(url) not in linked]
        jobs = [(self._queue.product_url, url_id, url) for url_id, url in own_urls]
        jobs += [(self._queue.link, link_id, url) for link_id, url in link_rows]

        run_id = self._progress.start(len(jobs))
        for enqueue, obj_id, countdown in spread_schedule(jobs, settings.SCRAPE_SPREAD_SECONDS):
            enqueue(obj_id, run_id=run_id, countdown=countdown)

        logger.info(
            "refresh all: queued %s product URLs + %s partner links over %ss "
            "(%s product URLs covered by links)",
            len(own_urls),
            len(link_rows),
            settings.SCRAPE_SPREAD_SECONDS,
            len(url_rows) - len(own_urls),
        )
        if task_id:
            await self._complete_task(task_id, len(jobs))

    async def _complete_task(self, task_id: int, queued: int) -> None:
        try:
            async with self._uow_factory() as uow:
                task = await uow.tasks.get_by_id(task_id)
                if task:
                    task.status = "completed"
                    task.items_found = queued
                    task.completed_at = datetime.now(UTC)
                    await uow.commit()
        except Exception as exc:
            logger.warning("refresh all: failed to update ScrapingTask %s: %s", task_id, exc)
