import logging

from scrapling import Selector

from app.services.scraping.extraction.css import extract_css
from app.services.scraping.extraction.jsonld import product_nodes
from app.services.scraping.extraction.meta import extract_meta
from app.services.scraping.extraction.page import (
    h1_or_og_title,
    h1_text,
    itemprop_availability,
    og_image,
)
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.normalize import clean_price, normalize_availability
from app.services.scraping.shops.base import HtmlShopStrategy

logger = logging.getLogger(__name__)

_PRICE_SELECTORS = (
    "h3.special-price",
    ".special-price",
    "h3.product-price",
    '[class*="PriceAndBuy__price-new"]',
    '[class*="price-current"]',
)
_BUY_TEXTS = ("купити", "в кошик", "замовити", "в 1 клік", "add to cart")


def extract_wo_css(html: str) -> ScrapedProduct | None:
    try:
        page = Selector(html)
        if page.css('[class*="PriceAndBuyTellMe"]').first:
            # Sold out: the only prices left on the page belong to related items.
            return ScrapedProduct(
                title=h1_text(page) or "wo.ua product",
                price=None,
                availability="out_of_stock",
                raw_data={"source": "wo_sold"},
            )
        price = _price(page)
        title = h1_or_og_title(page)
        if not price or not title:
            return None
        return ScrapedProduct(
            title=title,
            price=price,
            availability=_availability(page),
            image_url=og_image(page),
            raw_data={"source": "wo_css"},
        )
    except Exception as exc:
        logger.error("wo.ua CSS extraction failed: %s", exc)
    return None


def _price(page: Selector) -> float | None:
    for selector in _PRICE_SELECTORS:
        el = page.css(selector).first
        if el:
            price = clean_price(el.text)
            if price:
                return price
    return None


def _availability(page: Selector) -> str:
    availability = itemprop_availability(page)
    if availability != "unknown":
        return availability
    for el in page.css("button,a"):
        if any(word in (el.text or "").lower() for word in _BUY_TEXTS):
            return "in_stock"
    for node in product_nodes(page):
        offers = node.get("offers", {})
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        if isinstance(offers, dict) and offers.get("availability"):
            return normalize_availability(offers["availability"])
    return "unknown"


class WoStrategy(HtmlShopStrategy):
    name = "wo/lifestore"
    domains = ("wo.ua", "lifestore.com.ua")
    impersonate = True
    extractors = (extract_wo_css, extract_css, extract_meta)
