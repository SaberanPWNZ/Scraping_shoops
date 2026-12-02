import logging

from app.core.url_safety import UnsafeURLError, avalidate_public_url
from app.services.scraping.fetching.fetchers import Fetchers
from app.services.scraping.fetching.throttle import DomainThrottle
from app.services.scraping.models import FailureKind, FetchFailure, ScrapedProduct
from app.services.scraping.rate_limiter import clear_domain_penalty, penalize_domain
from app.services.scraping.shops.registry import get_strategy

logger = logging.getLogger(__name__)


class ProductScraper:
    def __init__(self, timeout: int = 30, max_retries: int = 2):
        self.fetchers = Fetchers.create(timeout, max_retries)
        self._throttle = DomainThrottle()

    @property
    def last_failure(self) -> FetchFailure | None:
        return self.fetchers.failures.last

    @property
    def last_page(self) -> str | None:
        return self.fetchers.failures.page

    async def scrape(self, url: str) -> ScrapedProduct | None:
        failures = self.fetchers.failures
        failures.reset()
        try:
            await avalidate_public_url(url)
        except UnsafeURLError as exc:
            logger.warning("Refusing to scrape %s: %s", url, exc)
            failures.note(FailureKind.UNSAFE, str(exc))
            return None

        result = await self._scrape(url)
        if result:
            failures.clear()
            clear_domain_penalty(url)
            return result
        if failures.last is None:
            failures.note(FailureKind.PARSE, "товар не розпізнано на сторінці")
        if failures.last.kind == FailureKind.BLOCKED or failures.last.status == 429:
            penalize_domain(url)
        return None

    async def _scrape(self, url: str) -> ScrapedProduct | None:
        strategy = get_strategy(url)
        logger.info("Scraping (%s): %s", strategy.name, url)
        await self._throttle.wait(url)
        return await strategy.scrape(self.fetchers, url)
