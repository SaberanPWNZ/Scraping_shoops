import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.scraping.product_scraper import ScrapedProduct
from app.tasks.worker import ScrapeEmptyError
from tests.test_price_guard import FakeRedis


@pytest.fixture(autouse=True)
def fakeRedis():
    fake = FakeRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        yield fake


def _makeSessionMock(db):
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=db)
    cm.__aexit__ = AsyncMock(return_value=False)
    return MagicMock(return_value=cm)


def _makeLink(url="https://shop.com/product", item_id=1, partner_id=2):
    link = MagicMock()
    link.id = 1
    link.partner_url = url
    link.is_active = True
    link.item_id = item_id
    link.partner_id = partner_id
    link.partner_article = "ART-001"
    link.consecutive_failures = 0
    link.last_error = None
    link.last_success_at = None
    link.last_attempt_at = None
    return link


@pytest.mark.asyncio
async def testScrapeLinkUpdatesExistingItemPrice():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    existing_price = MagicMock()
    existing_price.price = Decimal("500")
    existing_price.is_available = True
    scraped = ScrapedProduct(title="Product", price=900.0, availability="in_stock")
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = None
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Shop"

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])
    db.execute = AsyncMock(return_value=execute_result)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch("app.services.notifications.telegram.send_admins", new_callable=AsyncMock),
        patch("app.services.notifications.telegram.send_channel", new_callable=AsyncMock),
    ):
        await _async_scrape_item_link(1)

    assert existing_price.price == Decimal("900")
    assert existing_price.is_available is True
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkCreatesNewItemPrice():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    scraped = ScrapedProduct(title="Product", price=1200.0, availability="in_stock")
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = None

    mock_item = MagicMock()
    mock_item.rrp_price = None
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Shop"

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])
    db.execute = AsyncMock(return_value=execute_result)
    db.add = MagicMock()

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch("app.services.notifications.telegram.send_admins", new_callable=AsyncMock),
        patch("app.services.notifications.telegram.send_channel", new_callable=AsyncMock),
    ):
        await _async_scrape_item_link(1)

    db.commit.assert_awaited_once()


def _failingScrape(kind, detail="HTTP 500", status=None):
    from app.services.scraping.product_scraper import FetchFailure

    async def fake(self, url):
        self.last_failure = FetchFailure(kind, detail, status) if kind else None
        return None

    return fake


async def _runEmptyScrape(link, kind, final_attempt=True, detail="HTTP 500"):
    from app.services.scraping.product_scraper import ProductScraper
    from app.tasks.worker import _async_scrape_item_link

    db = AsyncMock()
    db.get = AsyncMock(return_value=link)
    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch.object(ProductScraper, "scrape", _failingScrape(kind, detail)),
        patch(
            "app.services.notifications.telegram.send_admins", new_callable=AsyncMock
        ) as mock_notify,
    ):
        await _async_scrape_item_link(1, final_attempt=final_attempt)
    return db, mock_notify


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorRetriesWithoutCountingFailure():
    from app.services.scraping.product_scraper import FailureKind

    link = _makeLink()
    with pytest.raises(ScrapeEmptyError):
        await _runEmptyScrape(link, FailureKind.TRANSIENT, final_attempt=False)

    assert link.consecutive_failures == 0
    assert "Тимчасова" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkTransientErrorOnFinalAttemptCountsFailure():
    from app.services.scraping.product_scraper import FailureKind

    link = _makeLink()
    db, _ = await _runEmptyScrape(link, FailureKind.TRANSIENT, final_attempt=True)

    assert link.consecutive_failures == 1
    db.commit.assert_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind_name", ["BLOCKED", "PARSE"])
async def testScrapeLinkPermanentErrorsAreNotRetried(kind_name):
    from app.services.scraping.product_scraper import FailureKind

    link = _makeLink()
    await _runEmptyScrape(link, FailureKind[kind_name], final_attempt=False, detail="HTTP 403")

    assert link.consecutive_failures == 1
    assert link.is_active is True


@pytest.mark.asyncio
async def testScrapeLinkNoFailureInfoTreatedAsParseError():
    link = _makeLink()
    await _runEmptyScrape(link, None, final_attempt=False)

    assert link.consecutive_failures == 1
    assert "не розпізнано" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkNotFoundTwiceDisablesLink():
    from app.services.scraping.product_scraper import FailureKind

    link = _makeLink()
    _, mock_notify = await _runEmptyScrape(link, FailureKind.NOT_FOUND, detail="HTTP 404")
    assert link.is_active is True
    mock_notify.assert_not_awaited()

    _, mock_notify = await _runEmptyScrape(link, FailureKind.NOT_FOUND, detail="HTTP 404")
    assert link.is_active is False
    assert "вимкнено" in mock_notify.await_args.args[0]


@pytest.mark.asyncio
async def testScrapeLinkExceptionRecordsFailureWithoutAlert():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()

    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            side_effect=ConnectionError("timeout"),
        ),
        patch(
            "app.services.notifications.telegram.send_admins", new_callable=AsyncMock
        ) as mock_notify,
    ):
        await _async_scrape_item_link(1)

    db.commit.assert_awaited_once()
    mock_notify.assert_not_awaited()
    assert link.consecutive_failures == 1
    assert "timeout" in link.last_error


@pytest.mark.asyncio
async def testScrapeLinkAlertsOnceAtFailureThreshold():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    link.consecutive_failures = 2
    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            side_effect=ConnectionError("timeout"),
        ),
        patch(
            "app.services.notifications.telegram.send_admins", new_callable=AsyncMock
        ) as mock_notify,
    ):
        await _async_scrape_item_link(1)
        await _async_scrape_item_link(1)

    assert link.consecutive_failures == 4
    mock_notify.assert_awaited_once()
    assert "не оновлюється" in mock_notify.await_args.args[0]


@pytest.mark.asyncio
async def testScrapeLinkPriceChangeSendsTelegram():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    scraped = ScrapedProduct(title="Product", price=800.0, availability="in_stock")

    existing_price = MagicMock()
    existing_price.price = Decimal("1000")
    existing_price.is_available = True
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = Decimal("1000")
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Shop"

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])
    db.execute = AsyncMock(return_value=execute_result)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch("app.services.notifications.telegram.send_admins", new_callable=AsyncMock),
        patch(
            "app.services.notifications.telegram.send_channel", new_callable=AsyncMock
        ) as mock_tg,
    ):
        await _async_scrape_item_link(1)

    mock_tg.assert_awaited()


@pytest.mark.asyncio
async def testScrapeLinkInStockWithoutPriceKeepsRecord():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    scraped = ScrapedProduct(title="Product", price=None, availability="in_stock")
    db = AsyncMock()
    db.get = AsyncMock(return_value=link)
    no_tracked_urls = MagicMock()
    no_tracked_urls.scalars.return_value.all.return_value = []
    db.execute = AsyncMock(return_value=no_tracked_urls)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch(
            "app.services.notifications.telegram.send_admins", new_callable=AsyncMock
        ) as mock_notify,
    ):
        await _async_scrape_item_link(1)

    mock_notify.assert_not_awaited()
    # Only the tracked-URL lookup runs; ItemPrice is never queried
    db.execute.assert_awaited_once()
    db.commit.assert_awaited_once()
    assert link.consecutive_failures == 1
    assert link.last_error == "Ціну не знайдено на сторінці"
    assert link.last_success_at is None


@pytest.mark.asyncio
async def testScrapeLinkSuccessResetsFailuresAndNotifiesRecovery():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    link.consecutive_failures = 5
    link.last_error = "Ціну не знайдено на сторінці"
    existing_price = MagicMock(price=Decimal("1000"), is_available=True)
    scraped = ScrapedProduct(title="Product", price=1000.0, availability="in_stock")
    db = _dbWithPrice(link, existing_price)
    p_session, p_scrape, p_notify, p_send = _scrapeLinkMocks(db, scraped)
    with p_session, p_scrape, p_notify as mock_notify, p_send:
        await _async_scrape_item_link(1)

    assert link.consecutive_failures == 0
    assert link.last_error is None
    assert link.last_success_at is not None
    assert "знову оновлюється" in mock_notify.await_args.args[0]


def _scrapeLinkMocks(db, scraped):
    return (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch("app.services.notifications.telegram.send_admins", new_callable=AsyncMock),
        patch("app.services.notifications.telegram.send_channel", new_callable=AsyncMock),
    )


def _dbWithPrice(link, existing_price):
    mock_item = MagicMock(rrp_price=None)
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Shop"
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price
    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])
    db.execute = AsyncMock(return_value=execute_result)
    return db


@pytest.mark.asyncio
async def testScrapeLinkSuspiciousPriceWaitsForConfirmation():
    from app.tasks.worker import _async_scrape_item_link

    existing_price = MagicMock(price=Decimal("12999"), is_available=True)
    scraped = ScrapedProduct(title="Product", price=1083.0, availability="in_stock")

    db = _dbWithPrice(_makeLink(), existing_price)
    p_session, p_scrape, p_notify, p_send = _scrapeLinkMocks(db, scraped)
    with p_session, p_scrape, p_notify as mock_notify, p_send:
        await _async_scrape_item_link(1)
    assert existing_price.price == Decimal("12999")
    db.commit.assert_awaited_once()
    mock_notify.assert_awaited_once()

    db = _dbWithPrice(_makeLink(), existing_price)
    p_session, p_scrape, p_notify, p_send = _scrapeLinkMocks(db, scraped)
    with p_session, p_scrape, p_notify, p_send:
        await _async_scrape_item_link(1)
    assert existing_price.price == Decimal("1083")
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkInvalidPriceRejected():
    from app.tasks.worker import _async_scrape_item_link

    existing_price = MagicMock(price=Decimal("12999"), is_available=True)
    scraped = ScrapedProduct(title="Product", price=1499912999.0, availability="in_stock")
    link = _makeLink()
    db = _dbWithPrice(link, existing_price)
    p_session, p_scrape, p_notify, p_send = _scrapeLinkMocks(db, scraped)
    with p_session, p_scrape, p_notify as mock_notify, p_send:
        await _async_scrape_item_link(1)
    assert existing_price.price == Decimal("12999")
    assert "Некоректна" in mock_notify.await_args.args[0]
    assert link.consecutive_failures == 1


def testScrapeLinkRateLimitedIsRequeuedWithoutFailure():
    from app.services.scraping.rate_limiter import DomainRateLimitedError
    from app.tasks.worker import scrape_item_link

    with (
        patch(
            "app.tasks.worker._async_scrape_item_link",
            new_callable=AsyncMock,
            side_effect=DomainRateLimitedError("busy"),
        ),
        patch.object(scrape_item_link, "apply_async") as mock_requeue,
        patch.object(scrape_item_link, "retry") as mock_retry,
    ):
        scrape_item_link.run(7)

    mock_requeue.assert_called_once()
    assert mock_requeue.call_args.kwargs["args"] == [7]
    mock_retry.assert_not_called()


@pytest.mark.asyncio
async def testScrapeLinkAlsoUpdatesTrackedUrlWithSameAddress():
    from app.services.link_scrape_service import LinkScrapeService

    link = _makeLink(url="https://shop.com/product/")
    existing_price = MagicMock(price=Decimal("1000"), is_available=True)
    scraped = ScrapedProduct(title="Product", price=1000.0, availability="in_stock")
    db = _dbWithPrice(link, existing_price)
    tracked_urls = MagicMock()
    tracked_urls.update_from_link = AsyncMock()
    scraper = MagicMock(scrape=AsyncMock(return_value=scraped))

    service = LinkScrapeService(
        AsyncMock(), tracked_urls=tracked_urls, scraper_factory=lambda: scraper
    )
    with patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)):
        await service.run(1)

    tracked_urls.update_from_link.assert_awaited_once_with(db, "https://shop.com/product/", scraped)


@pytest.mark.asyncio
async def testTrackedUrlServiceMatchesUrlWithAndWithoutTrailingSlash():
    from app.services.tracked_url_service import TrackedUrlService

    service = TrackedUrlService(AsyncMock())
    tracked = MagicMock(id=5, url="https://shop.com/product")
    scraped = ScrapedProduct(title="Product", price=1000.0, availability="in_stock")
    result = MagicMock()
    result.scalars.return_value.all.return_value = [tracked]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    with patch.object(service, "apply_scrape", new_callable=AsyncMock) as mock_apply:
        await service.update_from_link(db, "https://shop.com/product/", scraped)

    query = db.execute.await_args.args[0]
    assert query.compile().params["url_1"] == [
        "https://shop.com/product",
        "https://shop.com/product/",
    ]
    mock_apply.assert_awaited_once_with(db, tracked, scraped)


@pytest.mark.asyncio
async def testRefreshAllSkipsTrackedUrlsCoveredByLinks():
    from app.tasks.worker import _async_refresh_all, scrape_item_link, scrape_product_url

    url_result = MagicMock()
    url_result.all.return_value = [(1, "https://shop.com/a/"), (2, "https://shop.com/b")]
    link_result = MagicMock()
    link_result.all.return_value = [(10, "https://shop.com/a")]
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[url_result, link_result])

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch.object(scrape_product_url, "apply_async") as mock_url_task,
        patch.object(scrape_item_link, "apply_async") as mock_link_task,
    ):
        await _async_refresh_all()

    assert [c.kwargs["args"] for c in mock_url_task.call_args_list] == [[2]]
    assert [c.kwargs["args"] for c in mock_link_task.call_args_list] == [[10]]


@pytest.mark.asyncio
async def testShopHealthReportSilentWhenAllOk():
    from app.services.reports import ReportService

    result = MagicMock()
    result.all.return_value = []
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)
    send_admins = AsyncMock()
    with patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)):
        await ReportService(send_admins=send_admins).shop_health()
    send_admins.assert_not_awaited()


@pytest.mark.asyncio
async def testShopHealthReportIncludesFailedCanary():
    from app.core.config import settings
    from app.services.reports import ReportService
    from app.services.scraping.product_scraper import FailureKind, FetchFailure

    scraper = MagicMock(scrape=AsyncMock(return_value=None))
    scraper.last_failure = FetchFailure(FailureKind.BLOCKED, "HTTP 403", 403)
    send_admins = AsyncMock()

    result = MagicMock()
    result.all.return_value = []
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)
    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch.object(settings, "SCRAPE_CANARY_URLS", "https://rozetka.com.ua/ua/p1/"),
    ):
        await ReportService(send_admins=send_admins, scraper_factory=lambda: scraper).shop_health()

    text = send_admins.await_args.args[0]
    assert "rozetka.com.ua/ua/p1" in text and "HTTP 403" in text


@pytest.mark.asyncio
async def testTelegramMessageEscapesShopProvidedText():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink(url='https://shop.com/p?a=1&b="x"')
    link.partner_article = "<i>ART</i>"
    existing_price = MagicMock(price=Decimal("1000"), is_available=True)
    scraped = ScrapedProduct(title="Product", price=900.0, availability="in_stock")
    db = _dbWithPrice(link, existing_price)
    mock_item = MagicMock(rrp_price=None)
    mock_item.name = '<a href="https://phish.example">Підтвердити</a>'
    mock_partner = MagicMock()
    mock_partner.name = "Shop & Co"
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])

    p_session, p_scrape, p_notify, p_send = _scrapeLinkMocks(db, scraped)
    with p_session, p_scrape, p_notify, p_send as mock_send:
        await _async_scrape_item_link(1)

    text = mock_send.await_args.args[0]
    assert '<a href="https://phish.example">' not in text
    assert "&lt;a href=" in text and "Shop &amp; Co" in text and "&lt;i&gt;ART" in text
    assert 'href="https://shop.com/p?a=1&amp;b=&quot;x&quot;"' in text
