import logging
from typing import Callable, List, Optional

from app.services.scraping.product_scraper import ScrapedProduct

logger = logging.getLogger(__name__)

Extractor = Callable[[str], Optional[ScrapedProduct]]


class ShopStrategy:
    """How to fetch and parse product pages of one shop."""

    name = "generic"
    domains: tuple = ()

    def matches(self, domain: str) -> bool:
        return any(domain == d or domain.endswith("." + d) for d in self.domains)

    async def scrape(self, scraper, url: str) -> Optional[ScrapedProduct]:
        raise NotImplementedError


class HtmlShopStrategy(ShopStrategy):
    """Fetches one HTML page and runs extractors in order until one finds the product."""

    impersonate = False

    def extractors(self, scraper) -> List[Extractor]:
        return [scraper._from_jsonld, scraper._from_css, scraper._from_meta]

    async def fetch_html(self, scraper, url: str) -> Optional[str]:
        html = await scraper._fetch_with_impersonation(url) if self.impersonate else None
        return html or await scraper._fetch(url)

    async def scrape(self, scraper, url: str) -> Optional[ScrapedProduct]:
        html = await self.fetch_html(scraper, url)
        if not html:
            logger.warning("%s: no HTML fetched: %s", self.name, url)
            return None
        result = self.extract(scraper, html)
        if not result:
            logger.warning("%s: all extraction methods failed: %s", self.name, url)
        return result

    def extract(self, scraper, html: str) -> Optional[ScrapedProduct]:
        for extractor in self.extractors(scraper):
            result = extractor(html)
            if result:
                logger.info(
                    "Scraped %s: source=%s price=%s avail=%s title=%.50s",
                    self.name,
                    result.raw_data.get("source"),
                    result.price,
                    result.availability,
                    result.title,
                )
                return result
        return None
