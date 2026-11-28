import logging
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

from app.domain.models.partner import ProductData
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications.events import TrackedUrlFailed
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
    def __init__(
        self,
        bus,
        scraper_factory: Callable = default_scraper,
        uow_factory: Callable[[], UnitOfWork] = UnitOfWork,
    ):
        self._bus = bus
        self._scraper_factory = scraper_factory
        self._uow_factory = uow_factory

    async def notify_failed(self, product_url_id: int) -> None:
        async with self._uow_factory() as uow:
            url_obj = await uow.product_urls.get_by_id(product_url_id)
            url_str = url_obj.url if url_obj else str(product_url_id)
        if "telemart" in url_str:
            logger.info("Suppressed failure notification for telemart URL: %s", url_str)
            return
        await self._bus.publish(TrackedUrlFailed(url_str))

    async def scrape(self, product_url_id: int) -> None:
        async with self._uow_factory() as uow:
            url_obj = await uow.product_urls.get_by_id(product_url_id)
            if not url_obj:
                return
            url = url_obj.url

        scraper = self._scraper_factory()
        scraped = await scraper.scrape(url)
        if not scraped:
            failure = scraper.last_failure
            logger.warning(
                "Scraping produced no data for URL %s: %s",
                url,
                failure.detail if failure else "unknown",
            )
            if is_retryable(failure):
                raise ScrapeEmptyError(f"No data scraped for {url}")
            return

        async with self._uow_factory() as uow:
            url_obj = await uow.product_urls.get_by_id(product_url_id)
            if not url_obj or url_obj.url != url:
                return
            await self.apply_scrape(uow, url_obj, scraped)
            try:
                await uow.commit()
            except Exception as exc:
                logger.error(
                    "scrape_tracked_url commit failed for product_url_id=%s: %s",
                    product_url_id,
                    exc,
                )
                raise

    async def apply_scrape(self, uow, url_obj, scraped) -> None:
        product_data = await uow.product_data.get_by_url(url_obj.id)

        if not product_data:
            uow.product_data.add(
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

        url_obj.is_processed = True

    async def update_from_link(self, uow, url: str, scraped) -> None:
        for url_obj in await uow.product_urls.with_urls(_url_variants(url)):
            await self.apply_scrape(uow, url_obj, scraped)
