import asyncio
import logging

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

logger = logging.getLogger(__name__)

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
)

celery_app.conf.beat_schedule = {
    "refresh-all-tracked-urls": {
        "task": "app.tasks.worker.refresh_all_tracked_urls",
        "schedule": crontab(hour="*/6", minute=0),
    },
}


@celery_app.task(
    name="app.tasks.worker.scrape_product_url",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def scrape_product_url(self, product_url_id: int):
    try:
        asyncio.run(_async_scrape(product_url_id))
    except Exception as exc:
        logger.error(f"scrape_product_url failed for id={product_url_id}: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(name="app.tasks.worker.refresh_all_tracked_urls")
def refresh_all_tracked_urls():
    asyncio.run(_async_refresh_all())


async def _async_scrape(product_url_id: int) -> None:
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import ItemPartnerLink, ItemPrice
    from app.domain.models.partner import (
        PartnerItem,
        PriceHistory,
        ProductData,
        ProductURL,
        URLMatch,
    )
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
            logger.warning(f"Scraping produced no data for URL {url_obj.url}")
            return

        pd_result = await db.execute(
            select(ProductData).where(ProductData.product_url_id == product_url_id)
        )
        product_data = pd_result.scalar_one_or_none()

        if not product_data:
            product_data = ProductData(
                product_url_id=product_url_id,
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
            db.add(product_data)
        else:
            old_price = product_data.price
            product_data.title = scraped.title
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
        await db.commit()


async def _sync_partner_price(db, product_data, url: str, scraped) -> None:
    from sqlalchemy import select

    from app.domain.models.item import ItemPartnerLink
    from app.domain.models.partner import PartnerItem, PriceHistory, URLMatch

    match_result = await db.execute(
        select(URLMatch).where(
            URLMatch.product_data_id == product_data.id,
            URLMatch.is_confirmed == True,
        ).limit(1)
    )
    if not match_result.scalar_one_or_none():
        return

    link_result = await db.execute(
        select(ItemPartnerLink).where(
            ItemPartnerLink.partner_url == url,
            ItemPartnerLink.is_active == True,
        ).limit(1)
    )
    link = link_result.scalar_one_or_none()
    if not link:
        return

    pi_result = await db.execute(
        select(PartnerItem).where(
            PartnerItem.partner_id == link.partner_id,
            PartnerItem.article == link.partner_article,
        ).limit(1)
    )
    partner_item = pi_result.scalar_one_or_none()
    if partner_item:
        partner_item.price = scraped.price
        partner_item.availability = scraped.availability or partner_item.availability
        db.add(PriceHistory(partner_item_id=partner_item.id, price=scraped.price))


async def _async_refresh_all() -> None:
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.domain.models.partner import ProductData, ProductURL, URLMatch

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ProductURL.id)
            .join(ProductData, ProductData.product_url_id == ProductURL.id)
            .join(URLMatch, URLMatch.product_data_id == ProductData.id)
            .where(URLMatch.is_confirmed == True)
            .distinct()
        )
        url_ids = [row[0] for row in result.all()]

    for url_id in url_ids:
        scrape_product_url.delay(url_id)

