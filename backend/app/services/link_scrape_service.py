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
from app.services.link_failures import LinkFailureRecorder
from app.services.link_price_events import change_events, confirmed_availability, link_title
from app.services.notifications.events import LinkRecovered
from app.services.price_evidence import capture_evidence
from app.services.rrp_violations import below_rrp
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
        self._failures = LinkFailureRecorder(bus, self._parser_watch)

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
            await self._failures.record(uow, link, f"Помилка парсингу: {error}", "error")
            return "error"

        if not scraped or is_unrecognized(scraped):
            failure = scraper.last_failure if not scraped else None
            return await self._failures.empty(uow, link, failure, final_attempt, scraper.last_page)

        silent = str(scraped.raw_data.get("source") or "").endswith("_redirect")
        price = Decimal(str(scraped.price)) if scraped.price is not None else None
        is_available = (scraped.availability or "").startswith("in_stock")

        if price is None and is_available:
            logger.warning(
                "scrape_item_link: price not found for link_id=%s url=%s, keeping previous record",
                link.id,
                link.partner_url,
            )
            await self._failures.record(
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
            title=link_title(context),
        )
        if rejection:
            await self._failures.record(uow, link, rejection, "price")
            return "price"

        recovered_after = link.consecutive_failures or 0
        failed_parsing = recovered_after > 0 and link.last_failure_kind == PARSE_FAILURE
        link.last_extractor = extractor_name(scraped)
        link.last_availability = (scraped.availability or "unknown")[:20]
        is_available = confirmed_availability(link, old_available, is_available)
        was_below = below_rrp(old_price, old_available, context.rrp)
        await capture_evidence(
            uow, link, context.rrp, price, is_available, was_below, scraper.last_page
        )
        await self._save(uow, link, existing, price, is_available)

        if failed_parsing:
            await self._parser_watch.succeeded(uow, link)
        if recovered_after >= settings.LINK_FAILURE_ALERT_THRESHOLD and not (
            failed_parsing and self._parser_watch.mutes_recovery(link.partner_id)
        ):
            await self._bus.publish(
                LinkRecovered(link.partner_url, recovered_after, link_title(context))
            )
        if not silent:
            for event in change_events(context, old_price, price, old_available, is_available):
                await self._bus.publish(event)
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
        if changed:
            link.last_change_at = now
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
