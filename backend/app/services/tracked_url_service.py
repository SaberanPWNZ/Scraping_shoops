"""Scraping of user-tracked product URLs (ProductURL -> ProductData)."""

import logging
from dataclasses import replace
from decimal import Decimal
from typing import Callable

from app.services.notifications.events import LinkContext, TrackedPriceChanged, TrackedUrlFailed
from app.services.scraping.errors import ScrapeEmptyError, is_retryable
from app.services.scraping.factory import default_scraper
from app.services.scraping.price_guard import check_price

logger = logging.getLogger(__name__)


def url_key(url: str) -> str:
    return url.strip().rstrip("/")


def _url_variants(url: str) -> list:
    key = url_key(url)
    return [key, key + "/"]


class TrackedUrlService:
    def __init__(self, bus, scraper_factory: Callable = default_scraper):
        self._bus = bus
        self._scraper_factory = scraper_factory

    async def notify_failed(self, product_url_id: int) -> None:
        from app.core.database import AsyncSessionLocal
        from app.domain.models.partner import ProductURL

        async with AsyncSessionLocal() as db:
            url_obj = await db.get(ProductURL, product_url_id)
            url_str = url_obj.url if url_obj else str(product_url_id)
        if "telemart" in url_str:
            logger.info("Suppressed failure notification for telemart URL: %s", url_str)
            return
        await self._bus.publish(TrackedUrlFailed(url_str))

    async def scrape(self, product_url_id: int) -> None:
        from app.core.database import AsyncSessionLocal
        from app.domain.models.partner import ProductURL

        async with AsyncSessionLocal() as db:
            url_obj = await db.get(ProductURL, product_url_id)
            if not url_obj:
                return

            scraper = self._scraper_factory()
            scraped = await scraper.scrape(url_obj.url)
            if not scraped:
                failure = scraper.last_failure
                logger.warning(
                    "Scraping produced no data for URL %s: %s",
                    url_obj.url,
                    failure.detail if failure else "unknown",
                )
                if is_retryable(failure):
                    raise ScrapeEmptyError(f"No data scraped for {url_obj.url}")
                return

            await self.apply_scrape(db, url_obj, scraped)
            try:
                await db.commit()
            except Exception as exc:
                logger.error(
                    "scrape_tracked_url commit failed for product_url_id=%s: %s",
                    product_url_id,
                    exc,
                )
                raise

    async def apply_scrape(self, db, url_obj, scraped) -> None:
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
            if await check_price("url", url_obj.id, old_price, new_price, url_obj.url):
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
                await self._sync_partner_price(db, product_data, url_obj.url, scraped)

        url_obj.is_processed = True

    async def find_by_url(self, db, url: str) -> list:
        from sqlalchemy import select

        from app.domain.models.partner import ProductURL

        result = await db.execute(select(ProductURL).where(ProductURL.url.in_(_url_variants(url))))
        return result.scalars().all()

    async def update_from_link(self, db, url: str, scraped) -> None:
        for url_obj in await self.find_by_url(db, url):
            await self.apply_scrape(db, url_obj, scraped)

    async def _sync_partner_price(self, db, product_data, url: str, scraped) -> None:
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
        if not partner_item:
            return

        old_pi_price = partner_item.price
        partner_item.price = scraped.price
        partner_item.availability = scraped.availability or partner_item.availability
        db.add(PriceHistory(partner_item_id=partner_item.id, price=scraped.price))

        if old_pi_price is None or scraped.price is None or scraped.availability != "in_stock":
            return
        new_price = Decimal(str(scraped.price))
        if old_pi_price == new_price:
            return

        item = await db.get(Item, link.item_id)
        partner = await db.get(Partner, link.partner_id)
        context = LinkContext(
            item_id=link.item_id,
            item_name=item.name if item else str(link.item_id),
            partner_id=link.partner_id,
            partner_name=partner.name if partner else str(link.partner_id),
            article=link.partner_article,
            url=url,
            rrp=item.rrp_price if item else None,
        )
        await self._bus.publish(TrackedPriceChanged(context, old_pi_price, new_price))
