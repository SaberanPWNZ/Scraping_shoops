import json
import logging
from typing import Optional

from scrapling import Selector


from app.services.scraping.product_scraper import (
    ScrapedProduct,
    _clean_price,
    _normalize_availability,
)
from app.services.scraping.shops.base import HtmlShopStrategy

logger = logging.getLogger(__name__)


def extract_wo_css(html: str) -> Optional[ScrapedProduct]:
    try:
        page = Selector(html)
        if page.css('[class*="PriceAndBuyTellMe"]').first:
            # Sold out: the only prices left on the page belong to related items.
            h1 = page.css("h1").first
            return ScrapedProduct(
                title=(h1.text or "").strip() if h1 else "wo.ua product",
                price=None,
                availability="out_of_stock",
                raw_data={"source": "wo_sold"},
            )
        price = None
        for sel in (
            "h3.special-price",
            ".special-price",
            "h3.product-price",
            '[class*="PriceAndBuy__price-new"]',
            '[class*="price-current"]',
        ):
            el = page.css(sel).first
            if el:
                price = _clean_price(el.text)
                if price:
                    logger.debug("wo/lifestore %r → price=%s", sel, price)
                    break
        if not price:
            return None
        h1 = page.css("h1").first
        title = h1.text.strip() if h1 else ""
        if not title:
            og = page.css('meta[property="og:title"]').first
            title = (og.attrib.get("content") or "") if og else ""
        if not title:
            return None
        availability = "unknown"
        avail_el = page.css('[itemprop="availability"]').first
        if avail_el:
            val = (
                avail_el.attrib.get("href") or avail_el.attrib.get("content") or avail_el.text or ""
            ).strip()
            if val:
                availability = _normalize_availability(val)
        if availability == "unknown":
            for el in page.css("button,a"):
                if any(
                    w in (el.text or "").lower()
                    for w in (
                        "купити",
                        "в кошик",
                        "замовити",
                        "в 1 клік",
                        "add to cart",
                    )
                ):
                    availability = "in_stock"
                    break
        if availability == "unknown":
            for s in page.css('script[type="application/ld+json"]'):
                try:
                    d = json.loads(s.text)
                    cands = d.get("@graph", [d]) if isinstance(d, dict) else d
                    if not isinstance(cands, list):
                        cands = [cands]
                    for item in cands:
                        if isinstance(item, dict) and item.get("@type") in (
                            "Product",
                            "product",
                        ):
                            offers = item.get("offers", {})
                            if isinstance(offers, list):
                                offers = offers[0] if offers else {}
                            avail = offers.get("availability", "")
                            if avail:
                                availability = _normalize_availability(avail)
                                break
                except Exception:
                    pass
        og_img = page.css('meta[property="og:image"]').first
        image = og_img.attrib.get("content") if og_img else None
        logger.debug(
            "wo/lifestore CSS extracted: price=%s avail=%s title=%.50s",
            price,
            availability,
            title,
        )
        return ScrapedProduct(
            title=title,
            price=price,
            availability=availability,
            image_url=image,
            raw_data={"source": "wo_css"},
        )
    except Exception as e:
        logger.error("wo.ua CSS extraction failed: %s", e)
    return None


class WoStrategy(HtmlShopStrategy):
    name = "wo/lifestore"
    domains = ("wo.ua", "lifestore.com.ua")
    impersonate = True

    def extractors(self, scraper):
        return [extract_wo_css, scraper._from_css, scraper._from_meta]
