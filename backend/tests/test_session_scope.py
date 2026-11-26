from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications.bus import EventBus
from app.services.tracked_url_service import TrackedUrlService
from tests.fakes import FakeUow
from tests.test_worker import _makeLink, _scraped, _uowWith, fakeRedis  # noqa: F401


class TrackingFactory:
    def __init__(self, uow):
        self.uow = uow
        self.open = 0
        self.opened = 0

    async def __aenter__(self):
        self.open += 1
        self.opened += 1
        return self.uow

    async def __aexit__(self, *exc):
        self.open -= 1
        return False

    def __call__(self):
        return self


class ScraperCheckingNoSession:
    last_failure = None

    def __init__(self, factory, result, on_scrape=None):
        self.factory, self.result, self.on_scrape = factory, result, on_scrape
        self.open_during_scrape = None

    async def scrape(self, url):
        self.open_during_scrape = self.factory.open
        if self.on_scrape:
            self.on_scrape()
        return self.result


@pytest.mark.asyncio
async def testLinkScrapeHoldsNoSessionWhileFetching():
    uow = _uowWith(_makeLink())
    factory = TrackingFactory(uow)
    scraper = ScraperCheckingNoSession(factory, _scraped(1200.0))

    await LinkScrapeService(EventBus(), scraper_factory=lambda: scraper, uow_factory=factory).run(1)

    assert scraper.open_during_scrape == 0
    assert factory.opened == 2 and factory.open == 0
    uow.prices.upsert.assert_awaited_once()


@pytest.mark.asyncio
async def testLinkResultIsDroppedWhenUrlChangedDuringScrape():
    link = _makeLink()
    uow = _uowWith(link)
    factory = TrackingFactory(uow)

    def editLink():
        link.partner_url = "https://shop.com/other"

    scraper = ScraperCheckingNoSession(factory, _scraped(1200.0), on_scrape=editLink)

    await LinkScrapeService(EventBus(), scraper_factory=lambda: scraper, uow_factory=factory).run(1)

    uow.prices.upsert.assert_not_awaited()
    uow.commit.assert_not_awaited()
    assert link.last_success_at is None


@pytest.mark.asyncio
async def testTrackedUrlScrapeHoldsNoSessionAndSkipsChangedUrl():
    url_obj = SimpleNamespace(id=5, url="https://shop.com/a", partner="shop")
    uow = FakeUow()
    uow.product_urls.get_by_id = AsyncMock(return_value=url_obj)
    factory = TrackingFactory(uow)

    def editUrl():
        url_obj.url = "https://shop.com/b"

    scraper = ScraperCheckingNoSession(factory, _scraped(10.0), on_scrape=editUrl)

    await TrackedUrlService(EventBus(), lambda: scraper, factory).scrape(5)

    assert scraper.open_during_scrape == 0
    uow.commit.assert_not_awaited()
