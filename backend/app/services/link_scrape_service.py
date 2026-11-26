"""Scraping of item-partner links: fetch, validate, store, raise events."""

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Callable, Optional

from app.core.config import settings
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkDisabled,
    LinkFailing,
    LinkRecovered,
    PriceChanged,
    RrpCrossed,
)
from app.services.scraping.errors import ScrapeEmptyError
from app.services.scraping.factory import default_scraper
from app.services.scraping.price_guard import check_price
from app.services.scraping.rate_limiter import DomainRateLimitedError
from app.services.tracked_url_service import TrackedUrlService

logger = logging.getLogger(__name__)

_FAILURE_MESSAGES = {
    "transient": "Тимчасова помилка сайту",
    "blocked": "Сайт блокує запити",
    "not_found": "Сторінку не знайдено",
    "parse": "Сторінку завантажено, але товар не розпізнано",
    "unsafe": "Адресу заборонено: вона веде у внутрішню мережу",
}


class LinkScrapeService:
    def __init__(
        self,
        bus,
        tracked_urls: Optional[TrackedUrlService] = None,
        scraper_factory: Callable = default_scraper,
    ):
        self._bus = bus
        self._scraper_factory = scraper_factory
        self._tracked_urls = tracked_urls or TrackedUrlService(bus, scraper_factory)

    async def run(self, link_id: int, final_attempt: bool = True) -> None:
        from app.core.database import AsyncSessionLocal
        from app.domain.models.item import ItemPartnerLink

        async with AsyncSessionLocal() as db:
            link = await db.get(ItemPartnerLink, link_id)
            if not link or not link.is_active:
                return
            await self._scrape(db, link, final_attempt)

    async def _scrape(self, db, link, final_attempt: bool) -> None:
        scraper = self._scraper_factory()
        try:
            scraped = await scraper.scrape(link.partner_url)
        except DomainRateLimitedError:
            raise
        except Exception as exc:
            logger.error(
                "scrape_item_link: exception for link_id=%s url=%s: %s",
                link.id,
                link.partner_url,
                exc,
            )
            await self._record_failure(db, link, f"Помилка парсингу: {exc}")
            return

        if not scraped:
            await self._handle_empty(db, link, scraper.last_failure, final_attempt)
            return

        await self._tracked_urls.update_from_link(db, link.partner_url, scraped)

        silent = str(scraped.raw_data.get("source") or "").endswith("_redirect")
        price = Decimal(str(scraped.price)) if scraped.price is not None else None
        is_available = (scraped.availability or "").startswith("in_stock")

        if price is None and is_available:
            logger.warning(
                "scrape_item_link: price not found for link_id=%s url=%s, keeping previous record",
                link.id,
                link.partner_url,
            )
            await self._record_failure(db, link, "Ціну не знайдено на сторінці")
            return

        existing = await self._current_price(db, link)
        old_price = existing.price if existing else None
        old_available = existing.is_available if existing else None

        rejection = await check_price(
            "link", link.id, old_price, price, link.partner_url, None if silent else self._bus
        )
        if rejection:
            await self._record_failure(db, link, rejection)
            return

        recovered_after = link.consecutive_failures or 0
        await self._save(db, link, existing, price, is_available)

        if recovered_after >= settings.LINK_FAILURE_ALERT_THRESHOLD:
            await self._bus.publish(LinkRecovered(link.partner_url, recovered_after))
        if not silent:
            await self._publish_changes(db, link, old_price, price, old_available, is_available)

    async def _current_price(self, db, link):
        from sqlalchemy import select

        from app.domain.models.item import ItemPrice

        result = await db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == link.item_id,
                ItemPrice.partner_id == link.partner_id,
            )
        )
        return result.scalar_one_or_none()

    async def _save(self, db, link, existing, price: Optional[Decimal], is_available: bool):
        from app.domain.models.item import ItemPrice, ItemPriceHistory

        now = datetime.now(timezone.utc)
        link.last_attempt_at = now
        link.last_success_at = now
        link.last_error = None
        link.consecutive_failures = 0

        if existing:
            if price is not None:
                existing.price = price
            existing.is_available = is_available
            existing.last_checked = now
        else:
            db.add(
                ItemPrice(
                    item_id=link.item_id,
                    partner_id=link.partner_id,
                    price=price or Decimal("0"),
                    is_available=is_available,
                    last_checked=now,
                )
            )
        if price is not None:
            db.add(
                ItemPriceHistory(
                    item_id=link.item_id,
                    partner_id=link.partner_id,
                    price=price,
                    is_available=is_available,
                )
            )
        await db.commit()
        logger.info(
            "scrape_item_link done: link_id=%s price=%s available=%s",
            link.id,
            price,
            is_available,
        )

    async def _link_context(self, db, link) -> LinkContext:
        from app.domain.models.item import Item
        from app.domain.models.partner import Partner

        item = await db.get(Item, link.item_id)
        partner = await db.get(Partner, link.partner_id)
        return LinkContext(
            item_id=link.item_id,
            item_name=item.name if item else str(link.item_id),
            partner_id=link.partner_id,
            partner_name=partner.name if partner else str(link.partner_id),
            article=link.partner_article,
            url=link.partner_url,
            rrp=item.rrp_price if item else None,
        )

    async def _publish_changes(self, db, link, old_price, price, old_available, is_available):
        context = await self._link_context(db, link)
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

    async def _record_failure(self, db, link, reason: str, count: bool = True) -> None:
        link.last_attempt_at = datetime.now(timezone.utc)
        link.last_error = reason[:300]
        if count:
            link.consecutive_failures = (link.consecutive_failures or 0) + 1
        await db.commit()

        if count and link.consecutive_failures == settings.LINK_FAILURE_ALERT_THRESHOLD:
            await self._bus.publish(
                LinkFailing(link.partner_url, reason, link.consecutive_failures)
            )

    async def _handle_empty(self, db, link, failure, final_attempt: bool) -> None:
        kind = failure.kind.value if failure else "parse"
        detail = f" ({failure.detail})" if failure and failure.detail else ""
        reason = _FAILURE_MESSAGES[kind] + detail
        logger.warning(
            "scrape_item_link: no data for link_id=%s url=%s: %s", link.id, link.partner_url, reason
        )

        if kind == "transient" and not final_attempt:
            await self._record_failure(db, link, reason, count=False)
            raise ScrapeEmptyError(f"{reason}: {link.partner_url}")

        await self._record_failure(db, link, reason)

        if (
            kind == "not_found"
            and link.consecutive_failures >= settings.LINK_NOT_FOUND_DISABLE_AFTER
        ):
            link.is_active = False
            await db.commit()
            await self._bus.publish(LinkDisabled(link.partner_url, detail))
