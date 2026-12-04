import asyncio
import contextlib
import logging
import random
from collections.abc import Awaitable, Callable

from app.core.logging_config import setup_logging
from app.core.monitoring import init_monitoring
from app.core.redis import get_redis
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.audit_service import AuditService
from app.services.catalog_service import CatalogService
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications import personal, telegram
from app.services.notifications.bus import get_event_bus
from app.services.price_evidence import PriceEvidenceService
from app.services.price_history_service import PriceHistoryMaintenance
from app.services.refresh_service import RefreshAllService
from app.services.reports import ReportService
from app.services.scrape_progress import REFRESH_LOCK_KEY, ScrapeProgress
from app.services.scraping.errors import ScrapeEmptyError  # noqa: F401  re-exported for callers
from app.services.scraping.rate_limiter import DomainRateLimitedError
from app.services.task_maintenance import TaskMaintenance
from app.services.weekly_rrp_report import WeeklyRrpReport
from app.tasks.celery_app import celery_app
from app.tasks.queue import CeleryScrapeQueue

setup_logging()
init_monitoring("celery")

logger = logging.getLogger(__name__)

_RATE_LIMITED_REQUEUE_SECONDS = (60, 180)


def _run_scrape(
    task,
    obj_id: int,
    run_id: str | None,
    scrape: Callable[[bool], Awaitable[None]],
) -> None:
    if ScrapeProgress().is_abandoned(run_id):
        logger.info("%s id=%s skipped: run %s was reset", task.name, obj_id, run_id)
        return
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


@celery_app.task(name="app.tasks.worker.refresh_all_tracked_urls")
def refresh_all_tracked_urls(task_id: int = 0):
    lock = get_redis().lock(REFRESH_LOCK_KEY, timeout=3600, blocking=False)
    service = RefreshAllService(CeleryScrapeQueue())
    if not lock.acquire(blocking=False):
        asyncio.run(service.skip(task_id, "Попереднє оновлення цін ще ставиться в чергу"))
        return
    try:
        asyncio.run(service.run(task_id))
    except Exception as exc:
        logger.error("refresh_all_tracked_urls failed: %s", exc)
        asyncio.run(service.fail(task_id, "Не вдалось поставити оновлення цін у чергу"))
    finally:
        with contextlib.suppress(Exception):
            lock.release()


@celery_app.task(name="app.tasks.worker.sync_catalog_sources")
def sync_catalog_sources():
    asyncio.run(_sync_catalog_sources())


async def _sync_catalog_sources():
    async with UnitOfWork() as uow:
        await CatalogService(uow).import_all()


@celery_app.task(name="app.tasks.worker.send_shop_health_report")
def send_shop_health_report():
    asyncio.run(ReportService().shop_health())


async def _purge_price_history() -> int:
    removed = await PriceHistoryMaintenance().purge_expired()
    async with UnitOfWork() as uow:
        return removed + await PriceEvidenceService(uow).purge_expired()


@celery_app.task(name="app.tasks.worker.purge_price_history")
def purge_price_history():
    return asyncio.run(_purge_price_history())


async def _purge_audit_log() -> int:
    async with UnitOfWork() as uow:
        return await AuditService(uow).purge_expired()


@celery_app.task(name="app.tasks.worker.purge_audit_log")
def purge_audit_log():
    return asyncio.run(_purge_audit_log())


@celery_app.task(name="app.tasks.worker.close_stale_tasks")
def close_stale_tasks():
    return asyncio.run(TaskMaintenance().close_stale())


@celery_app.task(name="app.tasks.worker.compact_price_history")
def compact_price_history():
    return asyncio.run(PriceHistoryMaintenance().compact())


@celery_app.task(name="app.tasks.worker.send_dumping_report")
def send_dumping_report():
    asyncio.run(ReportService().dumping())


@celery_app.task(name="app.tasks.worker.send_channel_digest")
def send_channel_digest():
    return asyncio.run(_flush_digests())


async def _flush_digests() -> int:
    return await telegram.flush_channel_digest() + await personal.flush_personal_digests()


@celery_app.task(name="app.tasks.worker.send_weekly_rrp_report")
def send_weekly_rrp_report():
    return asyncio.run(WeeklyRrpReport().send())
