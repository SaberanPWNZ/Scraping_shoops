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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock),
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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock),
    ):
        await _async_scrape_item_link(1)

    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkNoDataRaisesScrapeEmptyError():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()

    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
    ):
        with pytest.raises(ScrapeEmptyError):
            await _async_scrape_item_link(1)

    db.commit.assert_awaited_once()
    assert link.consecutive_failures == 1
    assert link.last_attempt_at is not None


@pytest.mark.asyncio
async def testScrapeLinkNoDataIntermediateRetryDoesNotCountFailure():
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink()
    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=None,
        ),
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
    ):
        with pytest.raises(ScrapeEmptyError):
            await _async_scrape_item_link(1, final_attempt=False)

    assert link.consecutive_failures == 0
    assert link.last_error is not None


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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock) as mock_notify,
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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock) as mock_notify,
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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock) as mock_tg,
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

    with (
        patch("app.core.database.AsyncSessionLocal", _makeSessionMock(db)),
        patch(
            "app.services.scraping.product_scraper.ProductScraper.scrape",
            new_callable=AsyncMock,
            return_value=scraped,
        ),
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock) as mock_notify,
    ):
        await _async_scrape_item_link(1)

    mock_notify.assert_not_awaited()
    db.execute.assert_not_awaited()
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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock),
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock),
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
