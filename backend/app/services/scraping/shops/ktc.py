from typing import Optional

from scrapling import Selector

from app.services.scraping.product_scraper import ScrapedProduct
from app.services.scraping.shops.base import HtmlShopStrategy


def extract_ktc_sold(html: str) -> Optional[ScrapedProduct]:
    # Sold-out pages have no JSON-LD; the generic CSS fallback would take a related item's price.
    page = Selector(html)
    main = page.css("#product__priceinner-main").first
    if not main or not main.css(".product__price-sold"):
        return None
    h1 = page.css("h1").first
    return ScrapedProduct(
        title=(h1.text or "").strip() if h1 else "ktc.ua product",
        price=None,
        availability="out_of_stock",
        raw_data={"source": "ktc_sold"},
    )


class KtcStrategy(HtmlShopStrategy):
    name = "ktc"
    domains = ("ktc.ua",)

    def extractors(self, scraper):
        return [extract_ktc_sold, scraper._from_jsonld, scraper._from_css, scraper._from_meta]
