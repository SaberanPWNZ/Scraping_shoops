import gzip
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import settings
from app.domain.link_health import shop_parser_broken
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications import telegram
from app.services.notifications.bus import EventBus
from app.services.notifications.events import (
    LinkFailing,
    LinkRecovered,
    ShopParserBroken,
    ShopParserRecovered,
)
from app.services.scraping.fetching.failures import FailureLog
from app.services.scraping.models import FailureKind, FetchFailure
from app.services.shop_parser_watch import RedisParserAlertState, ShopParserWatch
from tests.fakes import FakeScraper, FakeUow
from tests.test_worker import _makeLink, _scraped, _uowWith

PAGE = "<html><body>нова верстка</body></html>"
SHOP = SimpleNamespace(id=2, name="Shop & Co", slug="shop.co")


class MemoryState:
    def __init__(self, broken=False, recovered=False):
        self.broken = broken
        self.alerted = False
        self.recovered = recovered

    def is_broken(self, partner_id):
        return self.broken

    def recently_recovered(self, partner_id):
        return self.recovered

    def mark_broken(self, partner_id):
        self.broken, self.recovered = True, False
        due, self.alerted = not self.alerted, True
        return due

    def mark_recovered(self, partner_id):
        was, self.broken, self.alerted = self.broken, False, False
        self.recovered = self.recovered or was
        return was


class Recorder:
    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)

    def of(self, kind):
        return [e for e in self.events if isinstance(e, kind)]


def _uow(total=10, failing=6, latest=None):
    uow = FakeUow()
    uow.links.parser_health = AsyncMock(return_value=(total, failing))
    uow.partners.get_by_id = AsyncMock(return_value=SHOP)
    uow.scrape_samples.latest_at = AsyncMock(return_value=latest)
    return uow


@pytest.mark.parametrize(
    "total,failing,broken",
    [(10, 5, True), (10, 4, False), (2, 2, False), (0, 0, False), (3, 2, True)],
)
def testShopParserBrokenNeedsEnoughLinksAndShare(total, failing, broken):
    assert shop_parser_broken(total, failing) is broken


@pytest.mark.asyncio
async def testParseFailureKeepsCompressedSampleAndPrunesOldOnes():
    uow = _uow(failing=0)
    link = _makeLink()

    await ShopParserWatch(Recorder(), MemoryState()).parse_failed(uow, link, "не розпізнано", PAGE)

    sample = uow.scrape_samples.add.call_args.args[0]
    assert gzip.decompress(sample.page_gz).decode() == PAGE
    assert (sample.partner_id, sample.link_id, sample.reason) == (2, 1, "не розпізнано")
    assert sample.page_size == len(PAGE.encode())
    uow.scrape_samples.prune.assert_awaited_once_with(2, settings.SCRAPE_SAMPLES_PER_SHOP)


@pytest.mark.asyncio
async def testSampleIsSkippedWithoutPageOrWhenARecentOneExists():
    recent = datetime.now(UTC) - timedelta(minutes=5)
    for uow, page in ((_uow(failing=0), None), (_uow(failing=0, latest=recent), PAGE)):
        await ShopParserWatch(Recorder(), MemoryState()).parse_failed(uow, _makeLink(), "x", page)
        uow.scrape_samples.add.assert_not_called()


@pytest.mark.asyncio
async def testSamplePageIsClippedToTheLimit():
    uow = _uow(failing=0)
    with patch.object(settings, "SCRAPE_SAMPLE_MAX_KB", 1):
        await ShopParserWatch(Recorder(), MemoryState()).parse_failed(
            uow, _makeLink(), "x", "я" * 4000
        )
    assert uow.scrape_samples.add.call_args.args[0].page_size == 1024


@pytest.mark.asyncio
async def testBrokenShopIsReportedOnceWithThePage():
    bus, state = Recorder(), MemoryState()
    watch = ShopParserWatch(bus, state)

    for _ in range(3):
        await watch.parse_failed(_uow(), _makeLink(), "не розпізнано", PAGE)

    [event] = bus.of(ShopParserBroken)
    assert (event.shop, event.failing, event.total) == ("Shop & Co", 6, 10)
    assert event.page == PAGE.encode()
    assert watch.mutes_failure(2)


@pytest.mark.asyncio
async def testFewFailingLinksDoNotReportTheShop():
    bus = Recorder()
    await ShopParserWatch(bus, MemoryState()).parse_failed(_uow(failing=2), _makeLink(), "x", PAGE)
    assert bus.events == []


@pytest.mark.asyncio
async def testRecoveryIsReportedWhenFailuresDropBelowThreshold():
    bus, state = Recorder(), MemoryState(broken=True)
    watch = ShopParserWatch(bus, state)

    await watch.succeeded(_uow(failing=6), _makeLink())
    assert bus.events == []

    await watch.succeeded(_uow(failing=1), _makeLink())
    await watch.succeeded(_uow(failing=0), _makeLink())

    assert [e.shop for e in bus.of(ShopParserRecovered)] == ["Shop & Co"]
    assert watch.mutes_recovery(2) and not watch.mutes_failure(2)


@pytest.mark.asyncio
async def testSuccessOfHealthyShopDoesNotQueryLinks():
    uow = _uow()
    await ShopParserWatch(Recorder(), MemoryState()).succeeded(uow, _makeLink())
    uow.links.parser_health.assert_not_awaited()


def _service(uow, scraper, state):
    bus = Recorder()
    watch = ShopParserWatch(bus, state)
    service = LinkScrapeService(
        bus, scraper_factory=lambda: scraper, uow_factory=uow.factory(), parser_watch=watch
    )
    return service, bus


def _failingLink(kind=None):
    link = _makeLink()
    link.consecutive_failures = settings.LINK_FAILURE_ALERT_THRESHOLD - 1
    link.last_failure_kind = kind
    return link


@pytest.mark.asyncio
async def testParseFailureOfBrokenShopDoesNotAlertPerLink():
    link = _failingLink()
    uow = _uowWith(link)
    uow.links.parser_health = AsyncMock(return_value=(10, 6))
    uow.partners.get_by_id = AsyncMock(return_value=SHOP)
    scraper = FakeScraper(None, FetchFailure(FailureKind.PARSE, "товар не розпізнано"))
    scraper.last_page = PAGE
    service, bus = _service(uow, scraper, MemoryState())

    await service.run(1)

    assert link.last_failure_kind == "parse"
    assert len(bus.of(ShopParserBroken)) == 1
    assert bus.of(LinkFailing) == []
    assert uow.scrape_samples.add.called


@pytest.mark.asyncio
async def testBlockedLinkOfBrokenShopStillAlerts():
    link = _failingLink()
    scraper = FakeScraper(None, FetchFailure(FailureKind.BLOCKED, "403"))
    service, bus = _service(_uowWith(link), scraper, MemoryState(broken=True))

    await service.run(1)

    assert link.last_failure_kind == "blocked"
    assert len(bus.of(LinkFailing)) == 1
    assert bus.of(ShopParserBroken) == []


@pytest.mark.asyncio
async def testRecoveredParseLinkIsQuietAfterShopRecovery():
    link = _failingLink("parse")
    link.consecutive_failures = settings.LINK_FAILURE_ALERT_THRESHOLD
    existing = SimpleNamespace(price=None, is_available=True, last_checked=None)
    service, bus = _service(
        _uowWith(link, existing), FakeScraper(_scraped(1000.0)), MemoryState(recovered=True)
    )

    await service.run(1)

    assert (link.consecutive_failures, link.last_failure_kind) == (0, None)
    assert bus.of(LinkRecovered) == []


@pytest.mark.asyncio
async def testRecoveredLinkOfOtherFailureStillReports():
    link = _failingLink("blocked")
    link.consecutive_failures = settings.LINK_FAILURE_ALERT_THRESHOLD
    existing = SimpleNamespace(price=None, is_available=True, last_checked=None)
    service, bus = _service(
        _uowWith(link, existing), FakeScraper(_scraped(1000.0)), MemoryState(recovered=True)
    )

    await service.run(1)

    assert len(bus.of(LinkRecovered)) == 1


class NxRedis:
    def __init__(self):
        self.store = {}
        self.ttl = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.store:
            return None
        self.store[key] = value
        self.ttl[key] = ex
        return True

    def delete(self, key):
        return 1 if self.store.pop(key, None) is not None else 0

    def close(self):
        pass


def testRedisStateAlertsOncePerCooldownAndRemembersRecovery():
    fake = NxRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        state = RedisParserAlertState()
        assert state.mark_broken(7) is True
        assert state.mark_broken(7) is False
        assert fake.ttl["shop_parser:7:alerted"] == settings.SHOP_PARSER_ALERT_COOLDOWN_HOURS * 3600
        assert state.is_broken(7) and not state.recently_recovered(7)

        assert state.mark_recovered(7) is True
        assert state.mark_recovered(7) is False
        assert not state.is_broken(7) and state.recently_recovered(7)
        assert state.mark_broken(7) is True


def testRedisStateFailsQuietWithoutRedis():
    with patch("app.core.redis.get_redis", side_effect=ConnectionError("down")):
        state = RedisParserAlertState()
        assert state.mark_broken(7) is False
        assert state.is_broken(7) is False


def testFailureLogKeepsOnlyTheLastFetchedPageOfAScrape():
    log = FailureLog()
    assert log.fetched("<a>") == "<a>"
    log.note(FailureKind.PARSE, "x")
    log.clear()
    assert log.page == "<a>"
    log.reset()
    assert (log.page, log.last) == (None, None)


def _broken(page):
    return ShopParserBroken("Shop <b>", "shop/../x", 6, 10, "https://s.ua/p?a=1&b=2", "<i>", page)


def testBrokenShopMessageEscapesShopText():
    text = telegram.format_shop_parser_broken(_broken(b"<html>"))
    assert "Shop &lt;b&gt;" in text and "&lt;i&gt;" in text and "a=1&amp;b=2" in text
    assert "6 з 10" in text and "вкладенні" in text
    assert telegram.sample_filename(_broken(None)).startswith("shop-x-")


@pytest.mark.asyncio
async def testBrokenShopIsSentWithPageAttachedOrAsText():
    with (
        patch.object(telegram, "send_admins_document", new_callable=AsyncMock) as document,
        patch.object(telegram, "send_admins", new_callable=AsyncMock) as text,
    ):
        bus = EventBus()
        telegram.register(bus)
        await bus.publish(_broken(b"<html>"))
        await bus.publish(_broken(None))

    caption, filename, content = document.await_args.args
    assert content == b"<html>" and filename.endswith(".html") and "Shop" in caption
    assert "вкладенні" not in text.await_args.args[0]


@pytest.mark.asyncio
async def testDocumentFailureFallsBackToText():
    with (
        patch.object(telegram.settings, "TELEGRAM_BOT_TOKEN", "t"),
        patch.object(telegram, "_recipients", AsyncMock(return_value={"1"})),
        patch.object(telegram, "send_document", AsyncMock(return_value=False)),
        patch.object(telegram, "send_to_chat", new_callable=AsyncMock) as send_text,
    ):
        await telegram.send_admins_document("caption", "a.html", b"x")
    send_text.assert_awaited_once_with("1", "caption")
