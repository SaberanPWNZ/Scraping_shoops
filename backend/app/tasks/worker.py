import asyncio
import logging
import random
from html import escape as _esc
from collections import defaultdict
from typing import Optional

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.services.scraping.rate_limiter import DomainRateLimitedError, domain_of

setup_logging()

logger = logging.getLogger(__name__)


class ScrapeEmptyError(Exception):
    pass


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
        asyncio.run(_async_scrape(product_url_id))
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
            asyncio.run(_notify_scrape_failure(product_url_id))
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


async def _notify_scrape_failure(product_url_id: int) -> None:
    from app.core.database import AsyncSessionLocal
    from app.domain.models.partner import ProductURL

    async with AsyncSessionLocal() as db:
        url_obj = await db.get(ProductURL, product_url_id)
        url_str = url_obj.url if url_obj else str(product_url_id)
    if "telemart" in url_str:
        logger.info("Suppressed failure notification for telemart URL: %s", url_str)
        return
    await _notify_admins_error(f"⚠️ <b>Не оновлено</b>\nURL: {_esc(url_str)}\nСпроби вичерпані")


async def _async_scrape(product_url_id: int) -> None:
    from app.core.database import AsyncSessionLocal
    from app.domain.models.partner import ProductURL
    from app.services.scraping.product_scraper import ProductScraper

    async with AsyncSessionLocal() as db:
        url_obj = await db.get(ProductURL, product_url_id)
        if not url_obj:
            return

        scraper = ProductScraper(
            timeout=settings.SCRAPING_TIMEOUT,
            max_retries=settings.SCRAPING_MAX_RETRIES,
        )
        scraped = await scraper.scrape(url_obj.url)
        if not scraped:
            failure = scraper.last_failure
            logger.warning(
                "Scraping produced no data for URL %s: %s",
                url_obj.url,
                failure.detail if failure else "unknown",
            )
            if _is_retryable(failure):
                raise ScrapeEmptyError(f"No data scraped for {url_obj.url}")
            return

        await _apply_scrape_to_product_url(db, url_obj, scraped)
        try:
            await db.commit()
        except Exception as exc:
            logger.error(
                "_async_scrape commit failed for product_url_id=%s: %s",
                product_url_id,
                exc,
            )
            raise


def _url_key(url: str) -> str:
    return url.strip().rstrip("/")


def _url_variants(url: str) -> list:
    key = _url_key(url)
    return [key, key + "/"]


async def _apply_scrape_to_product_url(db, url_obj, scraped) -> None:
    from dataclasses import replace
    from decimal import Decimal

    from sqlalchemy import select

    from app.domain.models.partner import ProductData

    pd_result = await db.execute(
        select(ProductData).where(ProductData.product_url_id == url_obj.id)
    )
    product_data = pd_result.scalar_one_or_none()

    if not product_data:
        db.add(
            ProductData(
                product_url_id=url_obj.id,
                title=scraped.title,
                price=scraped.price,
                rrp_price=scraped.rrp_price,
                article=scraped.article,
                ean=scraped.ean,
                availability=scraped.availability,
                image_url=scraped.image_url,
                description=scraped.description,
                raw_data=scraped.raw_data,
            )
        )
    else:
        old_price = product_data.price
        new_price = Decimal(str(scraped.price)) if scraped.price is not None else None
        if await _price_guard_rejection(
            "url", url_obj.id, old_price, new_price, url_obj.url, notify=False
        ):
            scraped = replace(scraped, price=None, rrp_price=product_data.rrp_price)
        product_data.title = scraped.title
        if scraped.price is not None:
            product_data.price = scraped.price
        product_data.rrp_price = scraped.rrp_price
        product_data.article = scraped.article
        product_data.ean = scraped.ean
        product_data.availability = scraped.availability
        product_data.image_url = scraped.image_url
        product_data.raw_data = scraped.raw_data

        if old_price != scraped.price and scraped.price is not None:
            await _sync_partner_price(db, product_data, url_obj.url, scraped)

    url_obj.is_processed = True


async def _find_tracked_urls(db, url: str) -> list:
    from sqlalchemy import select

    from app.domain.models.partner import ProductURL

    result = await db.execute(select(ProductURL).where(ProductURL.url.in_(_url_variants(url))))
    return result.scalars().all()


async def _update_tracked_urls_from_link(db, url: str, scraped) -> None:
    for url_obj in await _find_tracked_urls(db, url):
        await _apply_scrape_to_product_url(db, url_obj, scraped)


async def _sync_partner_price(db, product_data, url: str, scraped) -> None:
    from sqlalchemy import select

    from app.domain.models.item import Item, ItemPartnerLink
    from app.domain.models.partner import Partner, PartnerItem, PriceHistory, URLMatch

    match_result = await db.execute(
        select(URLMatch)
        .where(
            URLMatch.product_data_id == product_data.id,
            URLMatch.is_confirmed.is_(True),
        )
        .limit(1)
    )
    if not match_result.scalar_one_or_none():
        return

    link_result = await db.execute(
        select(ItemPartnerLink)
        .where(
            ItemPartnerLink.partner_url == url,
            ItemPartnerLink.is_active.is_(True),
        )
        .limit(1)
    )
    link = link_result.scalar_one_or_none()
    if not link:
        return

    pi_result = await db.execute(
        select(PartnerItem)
        .where(
            PartnerItem.partner_id == link.partner_id,
            PartnerItem.article == link.partner_article,
        )
        .limit(1)
    )
    partner_item = pi_result.scalar_one_or_none()
    if partner_item:
        from decimal import Decimal

        old_pi_price = partner_item.price
        partner_item.price = scraped.price
        partner_item.availability = scraped.availability or partner_item.availability
        db.add(PriceHistory(partner_item_id=partner_item.id, price=scraped.price))

        if old_pi_price is not None and scraped.price is not None:
            new_dec = Decimal(str(scraped.price))
            if old_pi_price != new_dec:
                if scraped.availability != "in_stock":
                    return
                direction = "📈" if new_dec > old_pi_price else "📉"
                item_obj = await db.get(Item, link.item_id)
                partner_obj = await db.get(Partner, link.partner_id)
                item_name = item_obj.name if item_obj else str(link.item_id)
                partner_name = partner_obj.name if partner_obj else str(link.partner_id)
                rrp = item_obj.rrp_price if item_obj else None
                rrp_line = ""
                if rrp:
                    if new_dec < rrp:
                        rrp_line = f"\n🔴 Нижче РРЦ ({rrp} ₴)"
                    elif new_dec > rrp:
                        rrp_line = f"\n🟡 Вище РРЦ ({rrp} ₴)"
                    else:
                        rrp_line = f"\n🟢 Рівно РРЦ ({rrp} ₴)"
                article = link.partner_article or ""
                msg = (
                    f"{direction} <b>{_esc(partner_name)}</b> — "
                    f"{_esc(item_name)} | {_esc(article)}\n"
                    f"{old_pi_price} → {new_dec} ₴{rrp_line}\n"
                    f'<a href="{_esc(url)}">перейти</a>'
                )
                await _notify_admins_error(msg)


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
        await _notify_admins_error(
            f"\u274c <b>\u041d\u0435 \u0432\u0434\u0430\u043b\u043e\u0441\u044c \u0437\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u0438 \u043c\u0430\u0441\u043e\u0432\u0435 \u043e\u043d\u043e\u0432\u043b\u0435\u043d\u043d\u044f</b>\n\u041f\u043e\u043c\u0438\u043b\u043a\u0430: {_esc(str(exc))}"  # noqa: E501
        )
        return

    linked_urls = {_url_key(url) for _, url in link_rows}
    jobs = []
    skipped_urls = 0
    for url_id, url in url_rows:
        if _url_key(url) in linked_urls:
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


async def _send_telegram_message(text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    chat_id = settings.TELEGRAM_CHAT_ID
    if not chat_id:
        return
    await _send_telegram_to(chat_id, text)


async def _send_telegram_to(chat_id: str, text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN or not chat_id:
        return
    import httpx as _httpx

    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with _httpx.AsyncClient(timeout=10) as client:
            await client.post(
                api_url, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
            )
    except Exception as e:
        logger.warning("Telegram DM to %s failed: %s", chat_id, e)


async def _notify_admins_error(text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.domain.models.user import User

    chat_ids: set[str] = set()
    for uid in settings.telegram_admin_ids_list:
        chat_ids.add(str(uid))

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(User.telegram_id).where(
                    User.is_active.is_(True),
                    User.telegram_id.isnot(None),
                    (User.is_staff.is_(True)) | (User.is_superuser.is_(True)),
                )
            )
            for (tid,) in result.all():
                if tid:
                    chat_ids.add(str(tid))
    except Exception as e:
        logger.warning("Failed to load admin telegram ids: %s", e)

    for cid in chat_ids:
        await _send_telegram_to(cid, text)


async def _price_guard_rejection(
    scope: str, obj_id: int, old_price, new_price, url: str, notify: bool = True
) -> Optional[str]:
    from app.services.scraping.price_guard import (
        PriceVerdict,
        clear_pending,
        confirm_suspicious,
        evaluate_price,
    )

    verdict = evaluate_price(old_price, new_price)
    if verdict == PriceVerdict.OK:
        if new_price is not None:
            clear_pending(scope, obj_id)
        return None

    if verdict == PriceVerdict.SUSPICIOUS and confirm_suspicious(scope, obj_id, new_price):
        logger.info(
            "price_guard: %s %s confirmed %s → %s (%s)", scope, obj_id, old_price, new_price, url
        )
        return None

    logger.warning(
        "price_guard: %s %s rejected %s → %s verdict=%s (%s)",
        scope,
        obj_id,
        old_price,
        new_price,
        verdict.value,
        url,
    )
    if verdict == PriceVerdict.INVALID:
        reason = f"Некоректна ціна: {new_price} ₴"
        text = f"❗ <b>Некоректна ціна</b>: {new_price} ₴ — не збережено\n{_esc(url)}"
    else:
        reason = f"Підозріла ціна: {old_price} → {new_price} ₴, очікує підтвердження"
        text = (
            f"🟠 <b>Підозріла ціна</b>: {old_price} → {new_price} ₴\n"
            f"Збережу, якщо наступний скан покаже те саме\n{_esc(url)}"
        )
    if notify:
        await _notify_admins_error(text)
    return reason


async def _record_link_failure(db, link, reason: str, count: bool = True) -> None:
    from datetime import datetime, timezone

    link.last_attempt_at = datetime.now(timezone.utc)
    link.last_error = reason[:300]
    if count:
        link.consecutive_failures = (link.consecutive_failures or 0) + 1
    await db.commit()

    if count and link.consecutive_failures == settings.LINK_FAILURE_ALERT_THRESHOLD:
        await _notify_admins_error(
            f"🔴 <b>Прив'язка не оновлюється</b> ({link.consecutive_failures} разів поспіль)\n"
            f"{_esc(reason)}\n{_esc(link.partner_url)}"
        )


_FAILURE_MESSAGES = {
    "transient": "Тимчасова помилка сайту",
    "blocked": "Сайт блокує запити",
    "not_found": "Сторінку не знайдено",
    "parse": "Сторінку завантажено, але товар не розпізнано",
    "unsafe": "Адресу заборонено: вона веде у внутрішню мережу",
}


def _is_retryable(failure) -> bool:
    return failure is not None and failure.kind.value == "transient"


async def _handle_empty_link_scrape(db, link, failure, final_attempt: bool) -> None:
    kind = failure.kind.value if failure else "parse"
    detail = f" ({failure.detail})" if failure and failure.detail else ""
    reason = _FAILURE_MESSAGES[kind] + detail
    logger.warning(
        "scrape_item_link: no data for link_id=%s url=%s: %s", link.id, link.partner_url, reason
    )

    if kind == "transient" and not final_attempt:
        await _record_link_failure(db, link, reason, count=False)
        raise ScrapeEmptyError(f"{reason}: {link.partner_url}")

    await _record_link_failure(db, link, reason)

    if kind == "not_found" and link.consecutive_failures >= settings.LINK_NOT_FOUND_DISABLE_AFTER:
        link.is_active = False
        await db.commit()
        await _notify_admins_error(
            f"🗑 <b>Прив'язку вимкнено</b>: сторінка не існує{_esc(detail)}\n"
            f"{_esc(link.partner_url)}"
        )


async def _async_scrape_item_link(link_id: int, final_attempt: bool = True) -> None:
    from sqlalchemy import select
    from decimal import Decimal

    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import ItemPartnerLink, ItemPrice, ItemPriceHistory
    from app.services.scraping.product_scraper import ProductScraper

    async with AsyncSessionLocal() as db:
        link = await db.get(ItemPartnerLink, link_id)
        if not link or not link.is_active:
            return

        scraper = ProductScraper(
            timeout=settings.SCRAPING_TIMEOUT,
            max_retries=settings.SCRAPING_MAX_RETRIES,
        )
        try:
            scraped = await scraper.scrape(link.partner_url)
        except DomainRateLimitedError:
            raise
        except Exception as exc:
            logger.error(
                "scrape_item_link: exception for link_id=%s url=%s: %s",
                link_id,
                link.partner_url,
                exc,
            )
            await _record_link_failure(db, link, f"Помилка парсингу: {exc}")
            return

        if not scraped:
            await _handle_empty_link_scrape(db, link, scraper.last_failure, final_attempt)
            return

        # The hourly refresh skips tracked URLs that a link already scrapes
        await _update_tracked_urls_from_link(db, link.partner_url, scraped)

        redirect_source = str(scraped.raw_data.get("source") or "")
        suppress_telegram_notifications = redirect_source.endswith("_redirect")

        price_val = Decimal(str(scraped.price)) if scraped.price is not None else None

        is_available = (scraped.availability or "").startswith(
            "in_stock"
        ) or scraped.availability == "in_stock"

        if price_val is None and is_available:
            logger.warning(
                "scrape_item_link: price not found for link_id=%s url=%s, keeping previous record",
                link_id,
                link.partner_url,
            )
            await _record_link_failure(db, link, "Ціну не знайдено на сторінці")
            return

        result = await db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == link.item_id,
                ItemPrice.partner_id == link.partner_id,
            )
        )
        existing_price = result.scalar_one_or_none()

        old_price = existing_price.price if existing_price else None
        old_available = existing_price.is_available if existing_price else None

        rejection = await _price_guard_rejection(
            "link",
            link_id,
            old_price,
            price_val,
            link.partner_url,
            notify=not suppress_telegram_notifications,
        )
        if rejection:
            await _record_link_failure(db, link, rejection)
            return

        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        recovered_after = link.consecutive_failures or 0
        link.last_attempt_at = now
        link.last_success_at = now
        link.last_error = None
        link.consecutive_failures = 0

        if existing_price:
            if price_val is not None:
                existing_price.price = price_val
            existing_price.is_available = is_available
            existing_price.last_checked = now
        else:
            db.add(
                ItemPrice(
                    item_id=link.item_id,
                    partner_id=link.partner_id,
                    price=price_val or Decimal("0"),
                    is_available=is_available,
                    last_checked=now,
                )
            )

        if price_val is not None:
            db.add(
                ItemPriceHistory(
                    item_id=link.item_id,
                    partner_id=link.partner_id,
                    price=price_val,
                    is_available=is_available,
                )
            )

        await db.commit()
        logger.info(
            "scrape_item_link done: link_id=%s price=%s available=%s",
            link_id,
            price_val,
            is_available,
        )

        if recovered_after >= settings.LINK_FAILURE_ALERT_THRESHOLD:
            await _notify_admins_error(
                f"✅ <b>Прив'язка знову оновлюється</b> (після {recovered_after} невдач)\n"
                f"{_esc(link.partner_url)}"
            )

        from app.domain.models.item import Item
        from app.domain.models.partner import Partner

        item = await db.get(Item, link.item_id)
        partner = await db.get(Partner, link.partner_id)
        partner_name = partner.name if partner else str(link.partner_id)
        item_name = item.name if item else str(link.item_id)

        link_html = f'<a href="{_esc(link.partner_url)}">перейти</a>'
        header = (
            f"<b>{_esc(partner_name)}</b> — {_esc(item_name)} | {_esc(str(link.partner_article))}"
        )
        rrp = item.rrp_price if item else None

        price_changed = old_price is not None and price_val is not None and old_price != price_val

        if price_changed and is_available and not suppress_telegram_notifications:
            direction = "📈" if price_val > old_price else "📉"
            if rrp:
                if price_val < rrp:
                    rrp_line = f"\n🔴 Нижче РРЦ ({rrp} ₴)"
                elif price_val == rrp:
                    rrp_line = f"\n🟢 Рівно РРЦ ({rrp} ₴)"
                else:
                    rrp_line = f"\n🟡 Вище РРЦ ({rrp} ₴)"
            else:
                rrp_line = ""
            msg = (
                f"{direction} {header}\n" f"{old_price} → {price_val} ₴{rrp_line}\n" f"{link_html}"
            )
            await _send_telegram_message(msg)

            await _dispatch_price_webhook(
                db,
                link.item_id,
                link.partner_id,
                item_name,
                partner_name,
                float(old_price),
                float(price_val),
                "price_change",
            )

        if (
            old_available is not None
            and old_available != is_available
            and not suppress_telegram_notifications
        ):
            old_circle = "🟢" if old_available else "🔴"
            new_circle = "🟢" if is_available else "🔴"
            old_str = "є в наявності" if old_available else "відсутній"
            new_str = "є в наявності" if is_available else "відсутній"
            msg = (
                f"📦 {header}\n" f"{old_circle} {old_str} → {new_circle} {new_str}\n" f"{link_html}"
            )
            await _send_telegram_message(msg)

            await _dispatch_availability_webhook(
                db,
                link.item_id,
                link.partner_id,
                item_name,
                partner_name,
                old_available,
                is_available,
            )

        if (
            not price_changed
            and is_available
            and price_val is not None
            and rrp is not None
            and not suppress_telegram_notifications
        ):
            old_was_above = old_price is None or old_price >= rrp
            old_was_below = old_price is not None and old_price < rrp

            if old_was_above and price_val < rrp:
                msg = f"🔴 {header}\n" f"Нижче РРЦ: {price_val} ₴ (РРЦ: {rrp} ₴)\n" f"{link_html}"
                await _send_telegram_message(msg)
            elif old_was_below and price_val >= rrp:
                label = "рівна РРЦ" if price_val == rrp else "повернулась вище РРЦ"
                circle = "�" if price_val == rrp else "🟡"
                msg = (
                    f"{circle} {header}\n"
                    f"Ціна {label}: {price_val} ₴ (РРЦ: {rrp} ₴)\n"
                    f"{link_html}"
                )
                await _send_telegram_message(msg)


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
    asyncio.run(_async_shop_health_report())


async def _check_canary_urls() -> list:
    from app.services.scraping.product_scraper import ProductScraper

    problems = []
    for url in settings.scrape_canary_urls:
        scraper = ProductScraper(
            timeout=settings.SCRAPING_TIMEOUT, max_retries=settings.SCRAPING_MAX_RETRIES
        )
        try:
            scraped = await scraper.scrape(url)
        except Exception as exc:
            problems.append(f"• {_esc(url)}\n  помилка: {_esc(str(exc))}")
            continue
        if not scraped:
            failure = scraper.last_failure
            detail = failure.detail if failure else "немає даних"
            problems.append(f"• {_esc(url)}\n  {_esc(detail)}")
        elif scraped.price is None and scraped.availability == "in_stock":
            problems.append(f"• {_esc(url)}\n  ціну не знайдено")
    return problems


async def _async_shop_health_report() -> None:
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import ItemPartnerLink
    from app.domain.models.partner import Partner
    from app.services.link_health import summarize_shop_health

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ItemPartnerLink, Partner.name)
            .join(Partner, Partner.id == ItemPartnerLink.partner_id)
            .where(ItemPartnerLink.is_active.is_(True))
        )
        links_by_shop = defaultdict(list)
        for link, partner_name in result.all():
            links_by_shop[partner_name].append(link)

    shop_problems = summarize_shop_health(links_by_shop)
    canary_problems = await _check_canary_urls()
    if not shop_problems and not canary_problems:
        logger.info("shop health report: all shops OK")
        return

    parts = ["🩺 <b>Стан парсингу магазинів</b>"]
    if shop_problems:
        parts.append(
            "\nМагазини, де більшість прив'язок не оновлюється (можливо, змінилась верстка):"
        )
        for p in shop_problems:
            parts.append(
                f"• <b>{_esc(p['shop'])}</b>: {p['bad']} з {p['total']} ({p['ratio']:.0%})"
            )
    if canary_problems:
        parts.append("\nКонтрольні сторінки не розпізнано:")
        parts.extend(canary_problems)
    await _notify_admins_error("\n".join(parts))


@celery_app.task(name="app.tasks.worker.send_dumping_report")
def send_dumping_report():
    asyncio.run(_async_dumping_report())


async def _async_dumping_report() -> None:
    from sqlalchemy import select, and_
    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import Item, ItemPrice
    from app.domain.models.partner import Partner

    async with AsyncSessionLocal() as db:
        dumping_result = await db.execute(
            select(Item.article, Item.rrp_price, ItemPrice.price, Partner.name)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                and_(
                    Item.rrp_price.isnot(None),
                    ItemPrice.price < Item.rrp_price,
                    ItemPrice.is_available.is_(True),
                )
            )
            .order_by(Item.article, Partner.name)
        )
        dumping_rows = dumping_result.all()

        avail_result = await db.execute(
            select(Item.article, Partner.name)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                and_(
                    ItemPrice.is_available.is_(True),
                    Item.status.notin_(["у наявності"]),
                    Item.status.isnot(None),
                )
            )
            .order_by(Item.article, Partner.name)
        )
        avail_rows = avail_result.all()

    if not dumping_rows and not avail_rows:
        return

    lines = []

    if dumping_rows:
        lines.append("🔴 <b>Демпінг</b>")
        for article, rrp, price, partner_name in dumping_rows:
            lines.append(
                f"  {_esc(str(article))} — <b>{_esc(partner_name)}</b>: {price} ₴ (РРЦ {rrp} ₴)"
            )

    if avail_rows:
        if lines:
            lines.append("")
        lines.append("⚠️ <b>Некоректна наявність</b>")
        for article, partner_name in avail_rows:
            lines.append(f"  {_esc(str(article))} — <b>{_esc(partner_name)}</b>")

    MAX_LEN = 4000
    msg = "\n".join(lines)
    if len(msg) > MAX_LEN:
        chunks = []
        current = ""
        for line in lines:
            if len(current) + len(line) + 1 > MAX_LEN:
                chunks.append(current)
                current = line
            else:
                current = f"{current}\n{line}" if current else line
        if current:
            chunks.append(current)
        for chunk in chunks:
            await _send_telegram_message(chunk)
    else:
        await _send_telegram_message(msg)


async def _dispatch_price_webhook(
    db, item_id, partner_id, item_name, partner_name, old_price, new_price, event_type
):
    try:
        from app.services.webhook_service import dispatch_webhooks

        await dispatch_webhooks(
            db,
            event_type,
            {
                "item_id": item_id,
                "item_name": item_name,
                "partner_id": partner_id,
                "partner_name": partner_name,
                "old_price": old_price,
                "new_price": new_price,
            },
        )
    except Exception as exc:
        logger.debug("webhook dispatch error: %s", exc)


async def _dispatch_availability_webhook(
    db, item_id, partner_id, item_name, partner_name, old_available, new_available
):
    try:
        from app.services.webhook_service import dispatch_webhooks

        await dispatch_webhooks(
            db,
            "availability_change",
            {
                "item_id": item_id,
                "item_name": item_name,
                "partner_id": partner_id,
                "partner_name": partner_name,
                "old_available": old_available,
                "new_available": new_available,
            },
        )
    except Exception as exc:
        logger.debug("webhook dispatch error: %s", exc)
