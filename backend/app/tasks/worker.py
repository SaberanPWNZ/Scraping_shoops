import asyncio
import logging
import random
from collections import defaultdict
from html import escape

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications.bus import get_event_bus
from app.services.notifications.telegram import send_admins
from app.services.scraping.errors import ScrapeEmptyError  # noqa: F401  re-exported for callers
from app.services.scraping.rate_limiter import DomainRateLimitedError, domain_of
from app.services.reports import ReportService
from app.services.tracked_url_service import TrackedUrlService, url_key

setup_logging()

logger = logging.getLogger(__name__)


def _requeue_rate_limited(task, obj_id: int, exc: Exception) -> None:
    countdown = random.uniform(60, 180)
    logger.info("%s id=%s requeued in %.0fs: %s", task.name, obj_id, countdown, exc)
    task.apply_async(args=[obj_id], countdown=countdown)


def _increment_scrape_progress():
    try:
        from app.core.redis import get_redis

        r = get_redis()
        r.incr("scrape_progress_done")
        r.close()
    except Exception as exc:
        logger.debug("_increment_scrape_progress redis error: %s", exc)


celery_app = Celery(
    "scraping_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Europe/Kiev",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    worker_max_memory_per_child=512000,
    result_expires=3600,
)

celery_app.conf.beat_schedule = {
    "refresh-all-tracked-urls": {
        "task": "app.tasks.worker.refresh_all_tracked_urls",
        "schedule": crontab(minute=0),
    },
    "sync-sheets-from-env": {
        "task": "app.tasks.worker.sync_sheets_from_env",
        "schedule": crontab(minute="*/10"),
    },
    "send-dumping-report": {
        "task": "app.tasks.worker.send_dumping_report",
        "schedule": crontab(hour=9, minute=0),
    },
    "send-shop-health-report": {
        "task": "app.tasks.worker.send_shop_health_report",
        "schedule": crontab(hour=8, minute=30),
    },
}


@celery_app.task(
    name="app.tasks.worker.scrape_product_url",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    rate_limit="60/m",
)
def scrape_product_url(self, product_url_id: int):
    try:
        asyncio.run(TrackedUrlService(get_event_bus()).scrape(product_url_id))
        _increment_scrape_progress()
    except DomainRateLimitedError as exc:
        _requeue_rate_limited(scrape_product_url, product_url_id, exc)
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            logger.error(
                "scrape_product_url exhausted retries for id=%s: %s",
                product_url_id,
                exc,
            )
            asyncio.run(TrackedUrlService(get_event_bus()).notify_failed(product_url_id))
            _increment_scrape_progress()
            return
        countdown = 2**self.request.retries * 60
        logger.warning(
            "scrape_product_url retry %d/%d for id=%s (in %ss): %s",
            self.request.retries + 1,
            self.max_retries,
            product_url_id,
            countdown,
            exc,
        )
        raise self.retry(exc=exc, countdown=countdown)


@celery_app.task(name="app.tasks.worker.refresh_all_tracked_urls")
def refresh_all_tracked_urls(task_id: int = 0):
    from app.core.redis import get_redis

    r = get_redis()
    lock = r.lock("refresh_all_lock", timeout=3600, blocking=False)
    if not lock.acquire(blocking=False):
        logger.info("refresh_all_tracked_urls: skipped — previous run still active")
        return
    try:
        asyncio.run(_async_refresh_all(task_id=task_id))
    except Exception as exc:
        logger.error("refresh_all_tracked_urls failed: %s", exc)
    finally:
        try:
            lock.release()
        except Exception:
            pass


def _spread_schedule(jobs: list, window: int) -> list:
    """Interleave jobs by domain and spread them evenly over the window."""
    by_domain = defaultdict(list)
    for task, obj_id, url in jobs:
        by_domain[domain_of(url)].append((task, obj_id))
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
        (task, obj_id, i * step + random.uniform(0, step))
        for i, (task, obj_id) in enumerate(ordered)
    ]


async def _async_refresh_all(task_id: int = 0) -> None:
    from datetime import datetime, timezone
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import ItemPartnerLink
    from app.domain.models.partner import ProductData, ProductURL, URLMatch

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ProductURL.id, ProductURL.url)
                .join(ProductData, ProductData.product_url_id == ProductURL.id)
                .join(URLMatch, URLMatch.product_data_id == ProductData.id)
                .where(URLMatch.is_confirmed.is_(True))
                .distinct()
            )
            url_rows = result.all()

            link_result = await db.execute(
                select(ItemPartnerLink.id, ItemPartnerLink.partner_url).where(
                    ItemPartnerLink.is_active.is_(True)
                )
            )
            link_rows = link_result.all()
    except Exception as exc:
        logger.error("_async_refresh_all: DB query failed: %s", exc)
        await send_admins(
            f"\u274c <b>\u041d\u0435 \u0432\u0434\u0430\u043b\u043e\u0441\u044c \u0437\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u0438 \u043c\u0430\u0441\u043e\u0432\u0435 \u043e\u043d\u043e\u0432\u043b\u0435\u043d\u043d\u044f</b>\n\u041f\u043e\u043c\u0438\u043b\u043a\u0430: {escape(str(exc))}"  # noqa: E501
        )
        return

    linked_urls = {url_key(url) for _, url in link_rows}
    jobs = []
    skipped_urls = 0
    for url_id, url in url_rows:
        if url_key(url) in linked_urls:
            skipped_urls += 1
            continue
        jobs.append((scrape_product_url, url_id, url))
    for link_id, url in link_rows:
        jobs.append((scrape_item_link, link_id, url))
    total = len(jobs)

    from app.core.redis import get_redis

    r = get_redis()
    r.set("scrape_progress_total", total)
    r.set("scrape_progress_done", 0)
    r.expire("scrape_progress_total", 7200)
    r.expire("scrape_progress_done", 7200)
    r.close()

    for task, obj_id, countdown in _spread_schedule(jobs, settings.SCRAPE_SPREAD_SECONDS):
        task.apply_async(args=[obj_id], countdown=countdown)

    logger.info(
        "_async_refresh_all: queued %s product URLs + %s partner links over %ss "
        "(%s product URLs covered by links)",
        len(url_rows) - skipped_urls,
        len(link_rows),
        settings.SCRAPE_SPREAD_SECONDS,
        skipped_urls,
    )

    if task_id:
        try:
            async with AsyncSessionLocal() as db:
                from app.domain.models.item import ScrapingTask

                task = await db.get(ScrapingTask, task_id)
                if task:
                    task.status = "completed"
                    task.items_found = total
                    task.completed_at = datetime.now(timezone.utc)
                    await db.commit()
        except Exception as exc:
            logger.warning("_async_refresh_all: failed to update ScrapingTask %s: %s", task_id, exc)


async def _async_scrape_item_link(link_id: int, final_attempt: bool = True) -> None:
    await LinkScrapeService(get_event_bus()).run(link_id, final_attempt)


@celery_app.task(
    name="app.tasks.worker.scrape_item_link",
    bind=True,
    max_retries=3,
    rate_limit="60/m",
)
def scrape_item_link(self, link_id: int):
    final_attempt = self.request.retries >= self.max_retries
    try:
        asyncio.run(_async_scrape_item_link(link_id, final_attempt=final_attempt))
        _increment_scrape_progress()
    except DomainRateLimitedError as exc:
        _requeue_rate_limited(scrape_item_link, link_id, exc)
    except Exception as exc:
        if final_attempt:
            logger.error("scrape_item_link exhausted retries for link_id=%s: %s", link_id, exc)
            _increment_scrape_progress()
            return
        countdown = 2**self.request.retries * 60
        logger.warning(
            "scrape_item_link retry %d/%d for link_id=%s (in %ss): %s",
            self.request.retries + 1,
            self.max_retries,
            link_id,
            countdown,
            exc,
        )
        raise self.retry(exc=exc, countdown=countdown)


@celery_app.task(name="app.tasks.worker.sync_sheets_from_env")
def sync_sheets_from_env():
    if not settings.GOOGLE_SHEET_ID:
        logger.info("GOOGLE_SHEET_ID not configured, skipping sheets sync")
        return
    asyncio.run(_async_sync_sheets())


async def _async_sync_sheets() -> None:
    from app.core.database import AsyncSessionLocal
    from app.services.google_sheets_service import GoogleSheetsService

    sheet_names = [
        s.strip()
        for s in (settings.GOOGLE_SHEET_NAMES or settings.GOOGLE_SHEET_NAME or "").split(",")
        if s.strip()
    ] or [""]

    gids = [s.strip() for s in (settings.GOOGLE_SHEET_GIDS or "").split(",") if s.strip()]

    pairs = [(name, gids[i] if i < len(gids) else "") for i, name in enumerate(sheet_names)]

    async with AsyncSessionLocal() as db:
        service = GoogleSheetsService(db)
        for sheet_name, gid in pairs:
            try:
                result = await service.import_items(
                    sheet_id=settings.GOOGLE_SHEET_ID,
                    sheet_name=sheet_name,
                    gid=gid,
                )
                await db.commit()
                logger.info(
                    "Sheets sync complete [%s]: created=%s updated=%s skipped=%s errors=%s",
                    sheet_name or "default",
                    result["created"],
                    result["updated"],
                    result["skipped"],
                    len(result["errors"]),
                )
            except Exception as exc:
                logger.error("Sheets sync failed for sheet=%s: %s", sheet_name or "default", exc)


@celery_app.task(name="app.tasks.worker.send_shop_health_report")
def send_shop_health_report():
    asyncio.run(ReportService().shop_health())


@celery_app.task(name="app.tasks.worker.send_dumping_report")
def send_dumping_report():
    asyncio.run(ReportService().dumping())
