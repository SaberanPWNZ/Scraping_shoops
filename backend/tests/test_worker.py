import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.scraping.product_scraper import ScrapedProduct
from app.tasks.worker import ScrapeEmptyError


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

    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testScrapeLinkExceptionSkipsCommitAndNotifies():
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

    db.commit.assert_not_awaited()
    mock_notify.assert_awaited_once()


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
async def testScrapeLinkOutOfStockDoesNotSendPriceNotification():
    """When a scraped item is out of stock, no price-related notifications should be sent."""
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink(url="https://foxtrot.com.ua/product")
    # Foxtrot redirect case: price is None, availability is out_of_stock
    scraped = ScrapedProduct(title="", price=None, availability="out_of_stock")

    existing_price = MagicMock()
    existing_price.price = Decimal("5000")
    existing_price.is_available = True  # was in stock before
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = Decimal("6000")
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Foxtrot"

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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock) as mock_err,
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock) as mock_tg,
    ):
        await _async_scrape_item_link(1)

    # "price not found" notification must NOT be sent when item is out of stock
    mock_err.assert_not_awaited()
    # The availability-change notification IS expected (in_stock → out_of_stock)
    mock_tg.assert_awaited_once()
    sent_msg = mock_tg.call_args[0][0]
    assert "📦" in sent_msg  # availability change message


@pytest.mark.asyncio
async def testScrapeLinkOutOfStockPriceNotUpdated():
    """When a scraped item is out of stock, the stored price should not be overwritten."""
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink(url="https://foxtrot.com.ua/product")
    # Out-of-stock page may still expose a (potentially stale) price
    scraped = ScrapedProduct(title="Product", price=1.0, availability="out_of_stock")

    existing_price = MagicMock()
    existing_price.price = Decimal("5000")
    existing_price.is_available = True
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = None
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Foxtrot"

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

    # The stored price must remain untouched when item is out of stock
    assert existing_price.price == Decimal("5000")
    # Availability must be updated
    assert existing_price.is_available is False


@pytest.mark.asyncio
async def testScrapeLinkOutOfStockNoPriceChangeNotification():
    """Price-change Telegram message must not be sent when item is out of stock."""
    from app.tasks.worker import _async_scrape_item_link

    link = _makeLink(url="https://telemart.ua/product")
    scraped = ScrapedProduct(title="Product", price=300.0, availability="out_of_stock")

    existing_price = MagicMock()
    existing_price.price = Decimal("500")
    existing_price.is_available = False  # already out of stock, no availability change
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = None
    mock_item.name = "Test Item"
    mock_partner = MagicMock()
    mock_partner.name = "Telemart"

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
        patch("app.tasks.worker._notify_admins_error", new_callable=AsyncMock) as mock_err,
        patch("app.tasks.worker._send_telegram_message", new_callable=AsyncMock) as mock_tg,
    ):
        await _async_scrape_item_link(1)

    # No notifications of any kind should fire
    mock_err.assert_not_awaited()
    mock_tg.assert_not_awaited()
