import logging
from urllib.parse import urlparse

from app.services.scraping.extraction import Extractor
from app.services.scraping.extraction.css import extract_css
from app.services.scraping.extraction.jsonld import extract_jsonld
from app.services.scraping.extraction.meta import extract_meta
from app.services.scraping.fetching.fetchers import Fetchers
from app.services.scraping.models import ScrapedProduct

logger = logging.getLogger(__name__)

DEFAULT_EXTRACTORS: tuple[Extractor, ...] = (extract_jsonld, extract_css, extract_meta)


class ShopStrategy:
    name = "generic"
    domains: tuple[str, ...] = ()

    def matches(self, domain: str) -> bool:
        return any(domain == d or domain.endswith("." + d) for d in self.domains)

    async def scrape(self, fetchers: Fetchers, url: str) -> ScrapedProduct | None:
        raise NotImplementedError


class HtmlShopStrategy(ShopStrategy):
    impersonate = False
    extractors: tuple[Extractor, ...] = DEFAULT_EXTRACTORS

    async def fetch_html(self, fetchers: Fetchers, url: str) -> str | None:
        html = await fetchers.impersonating.fetch(url) if self.impersonate else None
        return html or await fetchers.http.fetch(url)

    async def scrape(self, fetchers: Fetchers, url: str) -> ScrapedProduct | None:
        html = await self.fetch_html(fetchers, url)
        if not html:
            logger.warning("%s: no HTML fetched: %s", self.name, url)
            return None
        result = self.extract(html)
        if not result:
            logger.warning("%s: all extraction methods failed: %s", self.name, url)
        return result

    def extract(self, html: str) -> ScrapedProduct | None:
        for extractor in self.extractors:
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


class RedirectMeansSoldOutStrategy(HtmlShopStrategy):
    async def scrape(self, fetchers: Fetchers, url: str) -> ScrapedProduct | None:
        page = await fetchers.http.fetch_once(url)
        if page is None:
            return None
        if urlparse(url).path.rstrip("/") != urlparse(page.url).path.rstrip("/"):
            logger.info("%s redirect: %s → %s (out of stock)", self.name, url, page.url)
            return ScrapedProduct(
                title="",
                price=None,
                availability="out_of_stock",
                raw_data={"source": f"{self.name}_redirect", "redirected_to": page.url},
            )
        return self.extract(page.html)
