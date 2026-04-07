import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.scraping.product_scraper import ScrapedProduct


def _makeSessionMock(db):
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=db)
    cm.__aexit__ = AsyncMock(return_value=False)
    return MagicMock(return_value=cm)


def _makeLink(url='https://shop.com/product', item_id=1, partner_id=2):
    link = MagicMock()
    link.partner_url = url
    link.is_active = True
    link.item_id = item_id
    link.partner_id = partner_id
    return link


@pytest.mark.asyncio
async def testScrapeLinkUpdatesExistingItemPrice():
    from app.tasks.worker import _async_scrape_item_link
    link = _makeLink()
    existing_price = MagicMock()
    scraped = ScrapedProduct(title='Product', price=900.0, availability='in_stock')
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = existing_price

    mock_item = MagicMock()
    mock_item.rrp_price = None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item])
    db.execute = AsyncMock(return_value=execute_result)

    with patch('app.core.database.AsyncSessionLocal', _makeSessionMock(db)), \
         patch('app.services.scraping.product_scraper.ProductScraper.scrape',
               new_callable=AsyncMock, return_value=scraped), \
         patch('app.tasks.worker._notify_admins_error', new_callable=AsyncMock), \
         patch('app.tasks.worker._send_telegram_message', new_callable=AsyncMock):
        await _async_scrape_item_link(1)

    assert existing_price.price == Decimal('900')
    assert existing_price.is_available is True
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkCreatesNewItemPrice():
    from app.tasks.worker import _async_scrape_item_link
    link = _makeLink()
    scraped = ScrapedProduct(title='Product', price=1200.0, availability='in_stock')
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = None

    mock_item = MagicMock()
    mock_item.rrp_price = None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item])
    db.execute = AsyncMock(return_value=execute_result)
    db.add = MagicMock()

    with patch('app.core.database.AsyncSessionLocal', _makeSessionMock(db)), \
         patch('app.services.scraping.product_scraper.ProductScraper.scrape',
               new_callable=AsyncMock, return_value=scraped), \
         patch('app.tasks.worker._notify_admins_error', new_callable=AsyncMock), \
         patch('app.tasks.worker._send_telegram_message', new_callable=AsyncMock):
        await _async_scrape_item_link(1)

    db.add.assert_called_once()
    db.commit.assert_awaited_once()
    added_obj = db.add.call_args[0][0]
    assert added_obj.price == Decimal('1200')
    assert added_obj.is_available is True


@pytest.mark.asyncio
async def testScrapeLinkNoDataSkipsCommit():
    from app.tasks.worker import _async_scrape_item_link
    link = _makeLink()

    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with patch('app.core.database.AsyncSessionLocal', _makeSessionMock(db)), \
         patch('app.services.scraping.product_scraper.ProductScraper.scrape',
               new_callable=AsyncMock, return_value=None), \
         patch('app.tasks.worker._notify_admins_error', new_callable=AsyncMock) as mock_notify:
        await _async_scrape_item_link(1)

    db.commit.assert_not_awaited()
    mock_notify.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkExceptionSkipsCommitAndNotifies():
    from app.tasks.worker import _async_scrape_item_link
    link = _makeLink()

    db = AsyncMock()
    db.get = AsyncMock(return_value=link)

    with patch('app.core.database.AsyncSessionLocal', _makeSessionMock(db)), \
         patch('app.services.scraping.product_scraper.ProductScraper.scrape',
               new_callable=AsyncMock, side_effect=ConnectionError('timeout')), \
         patch('app.tasks.worker._notify_admins_error', new_callable=AsyncMock) as mock_notify:
        await _async_scrape_item_link(1)

    db.commit.assert_not_awaited()
    mock_notify.assert_awaited_once()


@pytest.mark.asyncio
async def testScrapeLinkPriceBelowRrpSendsTelegram():
    from app.tasks.worker import _async_scrape_item_link
    link = _makeLink()
    scraped = ScrapedProduct(title='Product', price=800.0, availability='in_stock')
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = MagicMock()

    mock_item = MagicMock()
    mock_item.rrp_price = Decimal('1000')
    mock_item.name = 'Test Item'
    mock_partner = MagicMock()
    mock_partner.name = 'Shop'

    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, mock_item, mock_partner])
    db.execute = AsyncMock(return_value=execute_result)

    with patch('app.core.database.AsyncSessionLocal', _makeSessionMock(db)), \
         patch('app.services.scraping.product_scraper.ProductScraper.scrape',
               new_callable=AsyncMock, return_value=scraped), \
         patch('app.tasks.worker._notify_admins_error', new_callable=AsyncMock), \
         patch('app.tasks.worker._send_telegram_message', new_callable=AsyncMock) as mock_tg:
        await _async_scrape_item_link(1)

    mock_tg.assert_awaited_once()
