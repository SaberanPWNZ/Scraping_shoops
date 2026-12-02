from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import settings
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications import telegram
from app.services.notifications.bus import EventBus
from app.services.scraping.models import FailureKind, FetchFailure, ScrapedProduct
from app.tasks.worker import ScrapeEmptyError
from tests.fakes import FakeScraper, FakeUow
from tests.test_price_guard import FakeRedis


@pytest.fixture(autouse=True)
def fakeRedis():
    fake = FakeRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        yield fake


def _makeLink(url="https://shop.com/product", item_id=1, partner_id=2):
    return SimpleNamespace(
        id=1,
        partner_url=url,
        is_active=True,
        item_id=item_id,
        partner_id=partner_id,
        partner_article="ART-001",
        consecutive_failures=0,
        last_error=None,
        last_success_at=None,
        last_attempt_at=None,
        pending_available=None,
        pending_available_count=0,
    )


def _uowWith(link, price=None, item_name="Test Item", partner_name="Shop", rrp=None):
    uow = FakeUow()
    item = SimpleNamespace(id=link.item_id, name=item_name, rrp_price=rrp)
    partner = SimpleNamespace(id=link.partner_id, name=partner_name)
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.items.get_by_id = AsyncMock(return_value=item)
    uow.partners.get_by_id = AsyncMock(return_value=partner)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=price)
    return uow


async def _run(uow, scraper, final_attempt=True, tracked_urls=None):
    bus = EventBus()
    telegram.register(bus)
    service = LinkScrapeService(
        bus, tracked_urls=tracked_urls, scraper_factory=lambda: scraper, uow_factory=uow.factory()
    )
    with (
        patch.object(telegram, "send_admins", new_callable=AsyncMock) as admins,
        patch.object(telegram, "send_channel", new_callable=AsyncMock) as channel,
    ):
        await service.run(1, final_attempt=final_attempt)
    return admins, channel


def _scraped(price, availability="in_stock"):
    return ScrapedProduct(title="Product", price=price, availability=availability)


@pytest.mark.asyncio
async def testScrapeLinkUpdatesExistingItemPrice():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("500"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)

    await _run(uow, FakeScraper(_scraped(900.0)))

    assert existing.price == Decimal("900")
    assert existing.is_available is True
    uow.commit.assert_awaited_once()
    assert uow.item_history.add.call_args.args[0].price == Decimal("900")


@pytest.mark.asyncio
async def testScrapeLinkSkipsHistoryWhenNothingChangedRecently():
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing)
    uow.item_history.last_recorded_at = AsyncMock(return_value=datetime.now(UTC))

    await _run(uow, FakeScraper(_scraped(900.0)))

    uow.item_history.add.assert_not_called()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkRecordsDailyHeartbeatForUnchangedPrice():
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing)
    stale = datetime.now(UTC) - timedelta(hours=settings.PRICE_HISTORY_HEARTBEAT_HOURS + 1)
    uow.item_history.last_recorded_at = AsyncMock(return_value=stale)

    await _run(uow, FakeScraper(_scraped(900.0)))

    assert uow.item_history.add.call_args.args[0].price == Decimal("900")


@pytest.mark.asyncio
async def testScrapeLinkRecordsHistoryWhenAvailabilityChanges():
    link = _makeLink()
    link.pending_available, link.pending_available_count = False, 1
    existing = SimpleNamespace(price=Decimal("900"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)
    uow.item_history.last_recorded_at = AsyncMock(return_value=datetime.now(UTC))

    with patch.object(settings, "AVAILABILITY_CONFIRM_SCRAPES", 2):
        await _run(uow, FakeScraper(_scraped(900.0, availability="out_of_stock")))

    assert uow.item_history.add.call_args.args[0].is_available is False


@pytest.mark.asyncio
async def testScrapeLinkCreatesNewItemPrice():
    uow = _uowWith(_makeLink(), price=None)

    await _run(uow, FakeScraper(_scraped(1200.0)))

    uow.prices.upsert.assert_awaited_once_with(1, 2, Decimal("1200"), True)
    uow.prices.add.assert_not_called()
    uow.commit.assert_awaited_once()


def _failing(kind, detail="HTTP 500"):
    return FakeScraper(failure=FetchFailure(kind, detail, None) if kind else None)


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorRetriesWithoutCountingFailure():
    link = _makeLink()
    with pytest.raises(ScrapeEmptyError):
        await _run(_uowWith(link), _failing(FailureKind.TRANSIENT), final_attempt=False)

    assert link.consecutive_failures == 0
    assert "Тимчасова" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorOnFinalAttemptCountsFailure():
    link = _makeLink()
    uow = _uowWith(link)

    await _run(uow, _failing(FailureKind.TRANSIENT), final_attempt=True)

    assert link.consecutive_failures == 1
    uow.commit.assert_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind_name", ["BLOCKED", "PARSE"])
async def testScrapeLinkPermanentErrorsAreNotRetried(kind_name):
    link = _makeLink()
    await _run(_uowWith(link), _failing(FailureKind[kind_name], "HTTP 403"), final_attempt=False)

    assert link.consecutive_failures == 1
    assert link.is_active is True


@pytest.mark.asyncio
async def testScrapeLinkNoFailureInfoTreatedAsParseError():
    link = _makeLink()
    await _run(_uowWith(link), _failing(None), final_attempt=False)

    assert link.consecutive_failures == 1
    assert "не розпізнано" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkNotFoundTwiceDisablesLink():
    link = _makeLink()
    admins, _ = await _run(_uowWith(link), _failing(FailureKind.NOT_FOUND, "HTTP 404"))
    assert link.is_active is True
    admins.assert_not_awaited()

    admins, _ = await _run(_uowWith(link), _failing(FailureKind.NOT_FOUND, "HTTP 404"))
    assert link.is_active is False
    assert "вимкнено" in admins.await_args.args[0]


@pytest.mark.asyncio
async def testScrapeLinkExceptionRecordsFailureWithoutAlert():
    link = _makeLink()
    uow = _uowWith(link)

    admins, _ = await _run(uow, FakeScraper(error=ConnectionError("timeout")))

    uow.commit.assert_awaited_once()
    admins.assert_not_awaited()
    assert link.consecutive_failures == 1
    assert "timeout" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkAlertsOnceAtFailureThreshold():
    link = _makeLink()
    link.consecutive_failures = 2
    scraper = FakeScraper(error=ConnectionError("timeout"))

    first, _ = await _run(_uowWith(link), scraper)
    second, _ = await _run(_uowWith(link), scraper)

    assert link.consecutive_failures == 4
    first.assert_awaited_once()
    assert "не оновлюється" in first.await_args.args[0]
    second.assert_not_awaited()


@pytest.mark.asyncio
async def testScrapeLinkPriceChangeSendsTelegram():
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(_makeLink(), existing, rrp=Decimal("1000"))

    _, channel = await _run(uow, FakeScraper(_scraped(800.0)))

    channel.assert_awaited()


@pytest.mark.asyncio
async def testScrapeLinkInStockWithoutPriceKeepsRecord():
    link = _makeLink()
    uow = _uowWith(link)

    admins, _ = await _run(uow, FakeScraper(_scraped(None)))

    admins.assert_not_awaited()
    uow.prices.get_by_item_and_partner.assert_not_awaited()
    uow.commit.assert_awaited_once()
    assert link.consecutive_failures == 1
    assert link.last_error == "Ціну не знайдено на сторінці"
    assert link.last_success_at is None


@pytest.mark.asyncio
async def testScrapeLinkSuccessResetsFailuresAndNotifiesRecovery():
    link = _makeLink()
    link.consecutive_failures = 5
    link.last_error = "Ціну не знайдено на сторінці"
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)

    admins, _ = await _run(_uowWith(link, existing), FakeScraper(_scraped(1000.0)))

    assert link.consecutive_failures == 0
    assert link.last_error is None
    assert link.last_success_at is not None
    assert "знову оновлюється" in admins.await_args.args[0]


@pytest.mark.asyncio
async def testScrapeLinkSuspiciousPriceWaitsForConfirmation():
    existing = SimpleNamespace(price=Decimal("12999"), is_available=True, last_checked=None)
    scraper = FakeScraper(_scraped(1083.0))

    uow = _uowWith(_makeLink(), existing)
    admins, _ = await _run(uow, scraper)
    assert existing.price == Decimal("12999")
    uow.commit.assert_awaited_once()
    admins.assert_awaited_once()

    uow = _uowWith(_makeLink(), existing)
    await _run(uow, scraper)
    assert existing.price == Decimal("1083")
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkInvalidPriceRejected():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("12999"), is_available=True, last_checked=None)

    admins, _ = await _run(_uowWith(link, existing), FakeScraper(_scraped(1499912999.0)))

    assert existing.price == Decimal("12999")
    assert "Некоректна" in admins.await_args.args[0]
    assert link.consecutive_failures == 1


@pytest.mark.asyncio
async def testScrapeLinkAlsoUpdatesTrackedUrlWithSameAddress():
    link = _makeLink(url="https://shop.com/product/")
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)
    scraped = _scraped(1000.0)
    tracked_urls = MagicMock(update_from_link=AsyncMock())

    await _run(uow, FakeScraper(scraped), tracked_urls=tracked_urls)

    tracked_urls.update_from_link.assert_awaited_once_with(
        uow, "https://shop.com/product/", scraped
    )


@pytest.mark.asyncio
async def testTelegramMessageEscapesShopProvidedText():
    link = _makeLink(url='https://shop.com/p?a=1&b="x"')
    link.partner_article = "<i>ART</i>"
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)
    uow = _uowWith(
        link,
        existing,
        item_name='<a href="https://phish.example">Підтвердити</a>',
        partner_name="Shop & Co",
    )

    _, channel = await _run(uow, FakeScraper(_scraped(900.0)))

    text = channel.await_args.args[0]
    assert '<a href="https://phish.example">' not in text
    assert "&lt;a href=" in text and "Shop &amp; Co" in text and "&lt;i&gt;ART" in text
    assert 'href="https://shop.com/p?a=1&amp;b=&quot;x&quot;"' in text


@pytest.mark.asyncio
async def testInactiveOrMissingLinkIsSkipped():
    scraper = FakeScraper(_scraped(1.0))
    for link in (None, SimpleNamespace(is_active=False)):
        uow = FakeUow()
        uow.links.get_by_id = AsyncMock(return_value=link)
        await _run(uow, scraper)
    assert scraper.urls == []


def testScrapeLinkRateLimitedIsRequeuedWithoutFailure():
    from app.services.scraping.rate_limiter import DomainRateLimitedError
    from app.tasks.worker import scrape_item_link

    with (
        patch("app.tasks.worker.asyncio.run", side_effect=DomainRateLimitedError("busy")),
        patch.object(scrape_item_link, "apply_async") as mock_requeue,
        patch.object(scrape_item_link, "retry") as mock_retry,
    ):
        scrape_item_link.run(7, run_id="run-1")

    mock_requeue.assert_called_once()
    assert mock_requeue.call_args.kwargs["args"] == [7]
    assert mock_requeue.call_args.kwargs["kwargs"] == {"run_id": "run-1"}
    mock_retry.assert_not_called()


@pytest.mark.asyncio
async def testTrackedUrlServiceMatchesUrlWithAndWithoutTrailingSlash():
    from app.services.tracked_url_service import TrackedUrlService

    uow = FakeUow()
    tracked = SimpleNamespace(id=5, url="https://shop.com/product")
    uow.product_urls.with_urls = AsyncMock(return_value=[tracked])
    service = TrackedUrlService(AsyncMock(), uow_factory=uow.factory())
    scraped = _scraped(1000.0)

    with patch.object(service, "apply_scrape", new_callable=AsyncMock) as mock_apply:
        await service.update_from_link(uow, "https://shop.com/product/", scraped)

    uow.product_urls.with_urls.assert_awaited_once_with(
        ["https://shop.com/product", "https://shop.com/product/"]
    )
    mock_apply.assert_awaited_once_with(uow, tracked, scraped)


@pytest.mark.asyncio
async def testTrackedUrlScrapeUpdatesProductDataWithoutNotifications():
    from app.services.tracked_url_service import TrackedUrlService

    uow = FakeUow()
    url_obj = SimpleNamespace(id=5, url="https://shop.com/p", is_processed=False)
    data = SimpleNamespace(id=8, price=Decimal("1000"), rrp_price=None)
    uow.product_urls.get_by_id = AsyncMock(return_value=url_obj)
    uow.product_data.get_by_url = AsyncMock(return_value=data)
    bus = MagicMock(publish=AsyncMock())

    service = TrackedUrlService(
        bus, scraper_factory=lambda: FakeScraper(_scraped(950.0)), uow_factory=uow.factory()
    )
    await service.scrape(5)

    assert url_obj.is_processed is True and data.price == 950.0
    bus.publish.assert_not_awaited()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testTrackedUrlFirstScrapeCreatesProductData():
    from app.services.tracked_url_service import TrackedUrlService

    uow = FakeUow()
    url_obj = SimpleNamespace(id=5, url="https://shop.com/p", is_processed=False)
    uow.product_urls.get_by_id = AsyncMock(return_value=url_obj)

    service = TrackedUrlService(
        AsyncMock(), scraper_factory=lambda: FakeScraper(_scraped(950.0)), uow_factory=uow.factory()
    )
    await service.scrape(5)

    created = uow.product_data.add.call_args.args[0]
    assert (created.product_url_id, created.price) == (5, 950.0)


@pytest.mark.asyncio
async def testRefreshAllSkipsTrackedUrlsCoveredByLinks():
    from app.services.refresh_service import RefreshAllService

    uow = FakeUow()
    uow.product_urls.confirmed_ids_and_urls = AsyncMock(
        return_value=[(1, "https://shop.com/a/"), (2, "https://shop.com/b")]
    )
    uow.links.active_ids_and_urls = AsyncMock(return_value=[(10, "https://shop.com/a")])
    queue = MagicMock()
    progress = MagicMock(start=MagicMock(return_value="run-9"))

    await RefreshAllService(queue, progress, uow_factory=uow.factory()).run()

    assert [c.args for c in queue.product_url.call_args_list] == [(2,)]
    assert [c.args for c in queue.link.call_args_list] == [(10,)]
    progress.start.assert_called_once_with(2)
    for call in queue.product_url.call_args_list + queue.link.call_args_list:
        assert call.kwargs["run_id"] == "run-9"


@pytest.mark.asyncio
async def testShopHealthReportSilentWhenAllOk():
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.links.active_with_partner_name = AsyncMock(return_value=[])
    send_admins = AsyncMock()

    await ReportService(send_admins=send_admins, uow_factory=uow.factory()).shop_health()

    send_admins.assert_not_awaited()


@pytest.mark.asyncio
async def testShopHealthReportIncludesFailedCanary():
    from app.core.config import settings
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.links.active_with_partner_name = AsyncMock(return_value=[])
    scraper = FakeScraper(failure=FetchFailure(FailureKind.BLOCKED, "HTTP 403", 403))
    send_admins = AsyncMock()

    with patch.object(settings, "SCRAPE_CANARY_URLS", "https://rozetka.com.ua/ua/p1/"):
        await ReportService(
            send_admins=send_admins, scraper_factory=lambda: scraper, uow_factory=uow.factory()
        ).shop_health()

    text = send_admins.await_args.args[0]
    assert "rozetka.com.ua/ua/p1" in text and "HTTP 403" in text


@pytest.mark.asyncio
async def testDumpingReportEscapesAndSplitsLongMessages():
    from app.services.reports import ReportService

    rows = [
        SimpleNamespace(
            article=f"A<{i}>",
            rrp_price=100,
            wholesale_price=None,
            price=90,
            partner_name="Shop & Co",
        )
        for i in range(200)
    ]
    uow = FakeUow()
    uow.prices.dumping = AsyncMock(return_value=rows)
    uow.prices.availability_mismatches = AsyncMock(
        return_value=[SimpleNamespace(article="B1", partner_name="Shop")]
    )
    send_channel = AsyncMock()

    await ReportService(send_channel=send_channel, uow_factory=uow.factory()).dumping()

    uow.prices.dumping.assert_awaited_once_with(by_article=True)
    messages = [c.args[0] for c in send_channel.await_args_list]
    assert len(messages) > 1 and all(len(m) <= 4000 for m in messages)
    joined = "\n".join(messages)
    assert "A&lt;0&gt;" in joined and "Shop &amp; Co" in joined and "Некоректна наявність" in joined


@pytest.mark.asyncio
async def testDumpingReportSilentWithoutRows():
    from app.services.reports import ReportService

    uow = FakeUow()
    uow.prices.dumping = AsyncMock(return_value=[])
    uow.prices.availability_mismatches = AsyncMock(return_value=[])
    send_channel = AsyncMock()

    await ReportService(send_channel=send_channel, uow_factory=uow.factory()).dumping()

    send_channel.assert_not_awaited()


def testCeleryQueueSendsTasksByName():
    from app.tasks.celery_app import celery_app
    from app.tasks.queue import CeleryScrapeQueue

    with patch.object(celery_app, "send_task") as send:
        CeleryScrapeQueue().link(7, run_id="r", countdown=30)

    send.assert_called_once_with(
        "app.tasks.worker.scrape_item_link", args=[7], kwargs={"run_id": "r"}, countdown=30
    )


def testScrapeProductUrlReportsFailureAfterLastRetry():
    from app.tasks.worker import scrape_product_url

    notify = AsyncMock()
    with (
        patch("app.tasks.worker.TrackedUrlService") as service_cls,
        patch.object(scrape_product_url, "max_retries", 0),
        patch("app.tasks.worker.ScrapeProgress"),
    ):
        service_cls.return_value.scrape = AsyncMock(side_effect=RuntimeError("down"))
        service_cls.return_value.notify_failed = notify
        scrape_product_url.run(5)

    notify.assert_awaited_once_with(5)
