from typing import Optional

from scrapling import Selector

from app.services.scraping.product_scraper import ScrapedProduct, _clean_price
from app.services.scraping.shops.base import HtmlShopStrategy


def add_telemart_old_price(result: Optional[ScrapedProduct], html: str) -> Optional[ScrapedProduct]:
    """Telemart's JSON-LD has only the current price; the crossed-out one is in the price card."""
    if not result or result.price is None or result.rrp_price:
        return result
    el = Selector(html).css(".card-block__price-old").first
    old = _clean_price(el.get_all_text(separator=" ")) if el else None
    if old and old > result.price:
        result.rrp_price = old
    return result


class TelemartStrategy(HtmlShopStrategy):
    name = "telemart"
    domains = ("telemart.ua",)

    def extractors(self, scraper):
        return [
            lambda html: add_telemart_old_price(scraper._from_jsonld(html), html),
            scraper._from_css,
            scraper._from_meta,
        ]
