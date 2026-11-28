from scrapling import Selector

from app.services.scraping.extraction.page import h1_text
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.shops.base import DEFAULT_EXTRACTORS, HtmlShopStrategy


def extract_ktc_sold(html: str) -> ScrapedProduct | None:
    # Sold-out pages have no JSON-LD; the generic CSS fallback would take a related item's price.
    page = Selector(html)
    main = page.css("#product__priceinner-main").first
    if not main or not main.css(".product__price-sold"):
        return None
    return ScrapedProduct(
        title=h1_text(page) or "ktc.ua product",
        price=None,
        availability="out_of_stock",
        raw_data={"source": "ktc_sold"},
    )


class KtcStrategy(HtmlShopStrategy):
    name = "ktc"
    domains = ("ktc.ua",)
    extractors = (extract_ktc_sold, *DEFAULT_EXTRACTORS)
