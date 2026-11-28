import logging

from scrapling import Selector

from app.services.scraping.extraction.page import h1_text, meta_content, og_image
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.normalize import clean_price

logger = logging.getLogger(__name__)


def extract_meta(html: str) -> ScrapedProduct | None:
    try:
        page = Selector(html)
        title = (
            meta_content(page, 'meta[property="og:title"]')
            or meta_content(page, 'meta[name="title"]')
            or h1_text(page)
        )
        if not title:
            return None
        price = meta_content(page, 'meta[property="product:price:amount"]') or meta_content(
            page, 'meta[property="og:price:amount"]'
        )
        return ScrapedProduct(
            title=title.strip(),
            price=clean_price(price),
            image_url=og_image(page),
            availability="unknown",
            raw_data={"source": "og_meta"},
        )
    except Exception as exc:
        logger.error("Meta extraction failed: %s", exc)
    return None
