import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.config import settings
from app.domain.link_health import PARSE_FAILURE
from app.domain.models.item import ItemPriceHistory
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.link_context import build_link_context
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkDisabled,
    LinkFailing,
    LinkRecovered,
    PriceChanged,
    RrpCrossed,
)
from app.services.scrape_metrics import (
    OUTCOME_OK,
    OUTCOME_RATE_LIMITED,
    RedisScrapeMetrics,
    shop_label,
)
from app.services.scraping.errors import ScrapeEmptyError
from app.services.scraping.factory import default_scraper
from app.services.scraping.models import extractor_name, is_unrecognized
from app.services.scraping.price_guard import check_price
from app.services.scraping.rate_limiter import DomainRateLimitedError
from app.services.shop_parser_watch import ShopParserWatch

logger = logging.getLogger(__name__)

_FAILURE_MESSAGES = {
    "transient": "Тимчасова помилка сайту",
    "blocked": "Сайт блокує запити",
    "not_found": "Сторінку не знайдено",
    "parse": "Сторінку завантажено, але товар не розпізнано",
    "unsafe": "Адресу заборонено: вона веде у внутрішню мережу",
}


def _title(context) -> str:
    return f"{context.partner_name} · {context.item_name}"


def _confirmed_availability(link, current: bool | None, seen: bool) -> bool:
    # Shops briefly show the opposite status; a change counts only once it repeats.
    if current is None or seen == current:
        link.pending_available, link.pending_available_count = None, 0
        return seen
    count = (link.pending_available_count or 0) + 1 if link.pending_available == seen else 1
    if count >= settings.AVAILABILITY_CONFIRM_SCRAPES:
        link.pending_available, link.pending_available_count = None, 0
        return seen
    link.pending_available, link.pending_available_count = seen, count
    return current


class LinkScrapeService:
    def __init__(
        self,
        bus,
        scraper_factory: Callable = default_scraper,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
        parser_watch: ShopParserWatch | None = None,
        metrics=None,
    ):
        self._bus = bus
        self._scraper_factory = scraper_factory
        self._uow_factory = uow_factory
        self._parser_watch = parser_watch or ShopParserWatch(bus)
        self._metrics = metrics or RedisScrapeMetrics()

    async def run(self, link_id: int, final_attempt: bool = True) -> None:
        # No session stays open while scraping: fetching can take minutes behind the rate limiter.
        async with self._uow_factory() as uow:
            link = await uow.links.get_by_id(link_id)
            if not link or not link.is_active:
                return
            url = link.partner_url
            partner = await uow.partners.get_by_id(link.partner_id)
            shop = shop_label(getattr(partner, "slug", None), link.partner_id)

        scraper = self._scraper_factory()
        error = None
        scraped = None
        started = time.monotonic()
        try:
            scraped = await scraper.scrape(url)
        except DomainRateLimitedError:
            self._metrics.record(shop, OUTCOME_RATE_LIMITED)
            raise
        except Exception as exc:
            error = exc
        seconds = time.monotonic() - started

        async with self._uow_factory() as uow:
            link = await uow.links.get_by_id(link_id)
            if not link or not link.is_active or link.partner_url != url:
                logger.info("scrape_item_link: link_id=%s changed while scraping, skipped", link_id)
                return
            try:
                outcome = await self._apply(uow, link, scraper, scraped, error, final_attempt)
            except ScrapeEmptyError:
                self._metrics.record(shop, "transient", seconds)
                raise
            self._metrics.record(shop, outcome, seconds)

    async def _apply(self, uow, link, scraper, scraped, error, final_attempt: bool) -> str:
        if error is not None:
            logger.error(
                "scrape_item_link: exception for link_id=%s url=%s: %s",
                link.id,
                link.partner_url,
                error,
            )
            await self._record_failure(uow, link, f"Помилка парсингу: {error}", "error")
            return "error"

        if not scraped or is_unrecognized(scraped):
            failure = scraper.last_failure if not scraped else None
            return await self._handle_empty(uow, link, failure, final_attempt, scraper.last_page)

        silent = str(scraped.raw_data.get("source") or "").endswith("_redirect")
        price = Decimal(str(scraped.price)) if scraped.price is not None else None
        is_available = (scraped.availability or "").startswith("in_stock")

        if price is None and is_available:
            logger.warning(
                "scrape_item_link: price not found for link_id=%s url=%s, keeping previous record",
                link.id,
                link.partner_url,
            )
            await self._record_failure(
                uow, link, "Ціну не знайдено на сторінці", PARSE_FAILURE, page=scraper.last_page
            )
            return PARSE_FAILURE

        existing = await self._current_price(uow, link)
        old_price = existing.price if existing else None
        old_available = existing.is_available if existing else None

        context = await build_link_context(uow, link)
        rejection = await check_price(
            "link",
            link.id,
            old_price,
            price,
            link.partner_url,
            None if silent else self._bus,
            title=_title(context),
        )
        if rejection:
            await self._record_failure(uow, link, rejection, "price")
            return "price"

        recovered_after = link.consecutive_failures or 0
        failed_parsing = recovered_after > 0 and link.last_failure_kind == PARSE_FAILURE
        link.last_extractor = extractor_name(scraped)
        link.last_availability = (scraped.availability or "unknown")[:20]
        is_available = _confirmed_availability(link, old_available, is_available)
        await self._save(uow, link, existing, price, is_available)

        if failed_parsing:
            await self._parser_watch.succeeded(uow, link)
        if recovered_after >= settings.LINK_FAILURE_ALERT_THRESHOLD and not (
            failed_parsing and self._parser_watch.mutes_recovery(link.partner_id)
        ):
            await self._bus.publish(
                LinkRecovered(link.partner_url, recovered_after, _title(context))
            )
        if not silent:
            await self._publish_changes(context, old_price, price, old_available, is_available)
        return OUTCOME_OK

    async def _current_price(self, uow, link):
        return await uow.prices.get_by_item_and_partner(link.item_id, link.partner_id)

    async def _save(self, uow, link, existing, price: Decimal | None, is_available: bool):
        now = datetime.now(UTC)
        link.last_attempt_at = now
        link.last_success_at = now
        link.last_error = None
        link.last_failure_kind = None
        link.consecutive_failures = 0

        changed = existing is None or (
            (price is not None and price != existing.price) or is_available != existing.is_available
        )
        if existing:
            if price is not None:
                existing.price = price
            existing.is_available = is_available
            existing.last_checked = now
        else:
            await uow.prices.upsert(link.item_id, link.partner_id, price, is_available)
        if price is not None and (changed or await self._history_due(uow, link, now)):
            uow.item_history.add(
                ItemPriceHistory(
                    item_id=link.item_id,
                    partner_id=link.partner_id,
                    price=price,
                    is_available=is_available,
                )
            )
        await uow.commit()
        logger.info(
            "scrape_item_link done: link_id=%s price=%s available=%s",
            link.id,
            price,
            is_available,
        )

    async def _history_due(self, uow, link, now: datetime) -> bool:
        last = await uow.item_history.last_recorded_at(link.item_id, link.partner_id)
        return last is None or now - last >= timedelta(hours=settings.PRICE_HISTORY_HEARTBEAT_HOURS)

    async def _publish_changes(self, context, old_price, price, old_available, is_available):
        price_changed = old_price is not None and price is not None and old_price != price

        if price_changed and is_available:
            await self._bus.publish(PriceChanged(context, old_price, price))

        if old_available is not None and old_available != is_available:
            await self._bus.publish(AvailabilityChanged(context, old_available, is_available))

        rrp = context.rrp
        if price_changed or not is_available or price is None or rrp is None:
            return
        was_below = old_price is not None and old_price < rrp
        if not was_below and price < rrp:
            await self._bus.publish(RrpCrossed(context, price, below=True))
        elif was_below and price >= rrp:
            await self._bus.publish(RrpCrossed(context, price, below=False))

    async def _record_failure(
        self,
        uow,
        link,
        reason: str,
        kind: str,
        count: bool = True,
        page: str | None = None,
    ) -> None:
        link.last_attempt_at = datetime.now(UTC)
        link.last_error = reason[:300]
        link.last_failure_kind = kind
        if count:
            link.consecutive_failures = (link.consecutive_failures or 0) + 1
        await uow.commit()

        parsing = kind == PARSE_FAILURE
        if count and parsing:
            await self._parser_watch.parse_failed(uow, link, reason, page)
        if (
            count
            and link.consecutive_failures == settings.LINK_FAILURE_ALERT_THRESHOLD
            and not (parsing and self._parser_watch.mutes_failure(link.partner_id))
        ):
            await self._bus.publish(
                LinkFailing(
                    link.partner_url,
                    reason,
                    link.consecutive_failures,
                    _title(await build_link_context(uow, link)),
                )
            )

    async def _handle_empty(
        self, uow, link, failure, final_attempt: bool, page: str | None = None
    ) -> str:
        kind = failure.kind.value if failure else "parse"
        detail = f" ({failure.detail})" if failure and failure.detail else ""
        reason = _FAILURE_MESSAGES[kind] + detail
        logger.warning(
            "scrape_item_link: no data for link_id=%s url=%s: %s", link.id, link.partner_url, reason
        )

        if kind == "transient" and not final_attempt:
            await self._record_failure(uow, link, reason, kind, count=False)
            raise ScrapeEmptyError(f"{reason}: {link.partner_url}")

        await self._record_failure(uow, link, reason, kind, page=page)

        if (
            kind == "not_found"
            and link.consecutive_failures >= settings.LINK_NOT_FOUND_DISABLE_AFTER
        ):
            link.is_active = False
            await uow.commit()
            await self._bus.publish(
                LinkDisabled(link.partner_url, detail, _title(await build_link_context(uow, link)))
            )
        return kind
