from scrapling import Selector

from app.services.scraping.extraction.css import extract_css
from app.services.scraping.extraction.jsonld import extract_jsonld
from app.services.scraping.extraction.meta import extract_meta
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.normalize import clean_price
from app.services.scraping.shops.base import HtmlShopStrategy


def extract_telemart_jsonld(html: str) -> ScrapedProduct | None:
    # JSON-LD has only the current price; the crossed-out one is in the price card.
    result = extract_jsonld(html)
    if not result or result.price is None or result.rrp_price:
        return result
    el = Selector(html).css(".card-block__price-old").first
    old = clean_price(el.get_all_text(separator=" ")) if el else None
    if old and old > result.price:
        result.rrp_price = old
    return result


class TelemartStrategy(HtmlShopStrategy):
    name = "telemart"
    domains = ("telemart.ua",)
    extractors = (extract_telemart_jsonld, extract_css, extract_meta)
