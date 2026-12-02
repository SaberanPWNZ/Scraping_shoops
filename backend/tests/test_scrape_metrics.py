from types import SimpleNamespace
from unittest.mock import patch

import pytest
from prometheus_client import CollectorRegistry, generate_latest

from app.api.metrics import ScrapeMetricsCollector
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications.bus import EventBus
from app.services.scrape_metrics import ScrapeMetricsSnapshot, shop_label
from app.services.scraping.errors import ScrapeEmptyError
from app.services.scraping.models import FailureKind, FetchFailure
from app.services.scraping.rate_limiter import DomainRateLimitedError
from tests.fakes import FakeScraper
from tests.test_worker import _makeLink, _scraped, _uowWith


class RecordingMetrics:
    def __init__(self):
        self.records = []

    def record(self, shop, outcome, seconds=None):
        self.records.append((shop, outcome, seconds is not None))


async def _scrape(scraper, final_attempt=True, slug="rozetka"):
    link = _makeLink()
    uow = _uowWith(link)
    uow.partners.get_by_id.return_value = SimpleNamespace(id=2, name="Rozetka", slug=slug)
    metrics = RecordingMetrics()
    service = LinkScrapeService(
        EventBus(), scraper_factory=lambda: scraper, uow_factory=uow.factory(), metrics=metrics
    )
    await service.run(1, final_attempt=final_attempt)
    return metrics.records


@pytest.mark.parametrize(
    "scraper,outcome",
    [
        (FakeScraper(_scraped(900.0)), "ok"),
        (FakeScraper(error=RuntimeError("boom")), "error"),
        (FakeScraper(None, FetchFailure(FailureKind.BLOCKED, "403")), "blocked"),
        (FakeScraper(None, FetchFailure(FailureKind.NOT_FOUND, "404")), "not_found"),
        (FakeScraper(_scraped(None)), "parse"),
    ],
)
async def testEveryScrapeRecordsItsOutcomeAndDuration(scraper, outcome):
    assert await _scrape(scraper) == [("rozetka", outcome, True)]


def _service(scraper, metrics):
    return LinkScrapeService(
        EventBus(),
        scraper_factory=lambda: scraper,
        uow_factory=_uowWith(_makeLink()).factory(),
        metrics=metrics,
    )


async def testRetriedTransientFailureIsRecordedBeforeTheRetry():
    metrics = RecordingMetrics()
    service = _service(FakeScraper(None, FetchFailure(FailureKind.TRANSIENT, "timeout")), metrics)
    with pytest.raises(ScrapeEmptyError):
        await service.run(1, final_attempt=False)
    assert metrics.records == [("partner-2", "transient", True)]


async def testRateLimitedScrapeIsCountedWithoutDuration():
    metrics = RecordingMetrics()
    service = _service(FakeScraper(error=DomainRateLimitedError("shop.com", 30)), metrics)
    with pytest.raises(DomainRateLimitedError):
        await service.run(1)
    assert metrics.records == [("partner-2", "rate_limited", False)]


def testShopLabelIsSafeForPrometheus():
    assert shop_label("Foxtrot UA", 3) == "foxtrot-ua"
    assert shop_label("", 3) == "partner-3"


class StaticMetrics:
    def snapshot(self):
        return ScrapeMetricsSnapshot(
            attempts={("rozetka", "ok"): 5, ("rozetka", "blocked"): 2},
            seconds={"rozetka": 12.5},
        )


class FakeBroker:
    def llen(self, key):
        return {"celery": 7}.get(key, 0)

    def hlen(self, key):
        return {"unacked": 40}.get(key, 0)

    def close(self):
        pass


def testCollectorExposesCountersAndQueueLength():
    registry = CollectorRegistry()
    registry.register(ScrapeMetricsCollector(StaticMetrics()))
    with patch("app.core.redis.get_redis", return_value=FakeBroker()):
        text = generate_latest(registry).decode()
    assert 'pricepulse_scrape_attempts_total{outcome="ok",shop="rozetka"} 5.0' in text
    assert 'pricepulse_scrape_attempts_total{outcome="blocked",shop="rozetka"} 2.0' in text
    assert 'pricepulse_scrape_duration_seconds_total{shop="rozetka"} 12.5' in text
    assert 'pricepulse_celery_queue_length{state="waiting"} 7.0' in text
    assert 'pricepulse_celery_queue_length{state="reserved"} 40.0' in text


def testCollectorSkipsScrapeMetricsWhenRedisIsDown():
    class Broken:
        def snapshot(self):
            raise ConnectionError("down")

    registry = CollectorRegistry()
    registry.register(ScrapeMetricsCollector(Broken()))
    assert "pricepulse" not in generate_latest(registry).decode()
