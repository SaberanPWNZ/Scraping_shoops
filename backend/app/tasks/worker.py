import asyncio
import contextlib
import logging
import random
from collections.abc import Awaitable, Callable

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.core.redis import get_redis
from app.services.google_sheets_service import sync_configured_sheets
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications.bus import get_event_bus
from app.services.price_history_service import PriceHistoryMaintenance
from app.services.refresh_service import RefreshAllService
from app.services.reports import ReportService
from app.services.scrape_progress import REFRESH_LOCK_KEY, ScrapeProgress
from app.services.scraping.errors import ScrapeEmptyError  # noqa: F401  re-exported for callers
from app.services.scraping.rate_limiter import DomainRateLimitedError
from app.services.tracked_url_service import TrackedUrlService
from app.tasks.celery_app import celery_app
from app.tasks.queue import CeleryScrapeQueue

setup_logging()

logger = logging.getLogger(__name__)

_RATE_LIMITED_REQUEUE_SECONDS = (60, 180)


def _run_scrape(
    task,
    obj_id: int,
    run_id: str | None,
    scrape: Callable[[bool], Awaitable[None]],
    on_exhausted: Callable[[], Awaitable[None]] | None = None,
) -> None:
    final_attempt = task.request.retries >= task.max_retries
    try:
        asyncio.run(scrape(final_attempt))
        ScrapeProgress().increment(run_id)
    except DomainRateLimitedError as exc:
        countdown = random.uniform(*_RATE_LIMITED_REQUEUE_SECONDS)
        logger.info("%s id=%s requeued in %.0fs: %s", task.name, obj_id, countdown, exc)
        task.apply_async(args=[obj_id], kwargs={"run_id": run_id}, countdown=countdown)
    except Exception as exc:
        if final_attempt:
            logger.error("%s exhausted retries for id=%s: %s", task.name, obj_id, exc)
            if on_exhausted:
                asyncio.run(on_exhausted())
            ScrapeProgress().increment(run_id)
            return
        countdown = 2**task.request.retries * 60
        logger.warning(
            "%s retry %d/%d for id=%s (in %ss): %s",
            task.name,
            task.request.retries + 1,
            task.max_retries,
            obj_id,
            countdown,
            exc,
        )
        raise task.retry(exc=exc, countdown=countdown) from exc


@celery_app.task(
    name="app.tasks.worker.scrape_item_link", bind=True, max_retries=3, rate_limit="60/m"
)
def scrape_item_link(self, link_id: int, run_id=None):
    service = LinkScrapeService(get_event_bus())
    _run_scrape(self, link_id, run_id, lambda final: service.run(link_id, final))


@celery_app.task(
    name="app.tasks.worker.scrape_product_url",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    rate_limit="60/m",
)
def scrape_product_url(self, product_url_id: int, run_id=None):
    service = TrackedUrlService(get_event_bus())
    _run_scrape(
        self,
        product_url_id,
        run_id,
        lambda _final: service.scrape(product_url_id),
        on_exhausted=lambda: service.notify_failed(product_url_id),
    )


@celery_app.task(name="app.tasks.worker.refresh_all_tracked_urls")
def refresh_all_tracked_urls(task_id: int = 0):
    lock = get_redis().lock(REFRESH_LOCK_KEY, timeout=3600, blocking=False)
    if not lock.acquire(blocking=False):
        logger.info("refresh_all_tracked_urls: skipped — previous run still active")
        return
    try:
        asyncio.run(RefreshAllService(CeleryScrapeQueue()).run(task_id))
    except Exception as exc:
        logger.error("refresh_all_tracked_urls failed: %s", exc)
    finally:
        with contextlib.suppress(Exception):
            lock.release()


@celery_app.task(name="app.tasks.worker.sync_sheets_from_env")
def sync_sheets_from_env():
    if not settings.GOOGLE_SHEET_ID:
        logger.info("GOOGLE_SHEET_ID not configured, skipping sheets sync")
        return
    asyncio.run(sync_configured_sheets())


@celery_app.task(name="app.tasks.worker.send_shop_health_report")
def send_shop_health_report():
    asyncio.run(ReportService().shop_health())


@celery_app.task(name="app.tasks.worker.purge_price_history")
def purge_price_history():
    return asyncio.run(PriceHistoryMaintenance().purge_expired())


@celery_app.task(name="app.tasks.worker.compact_price_history")
def compact_price_history():
    return asyncio.run(PriceHistoryMaintenance().compact())


@celery_app.task(name="app.tasks.worker.send_dumping_report")
def send_dumping_report():
    asyncio.run(ReportService().dumping())
