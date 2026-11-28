from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core.config import settings
from tests.fakes import FakeScraper
from tests.test_worker import _makeLink, _run, _scraped, _uowWith, fakeRedis  # noqa: F401


def _inStock():
    return SimpleNamespace(price=Decimal("1000"), is_available=True, last_checked=None)


@pytest.mark.asyncio
async def testOneOutOfStockScrapeChangesNothing():
    link, existing = _makeLink(), _inStock()

    _, channel = await _run(_uowWith(link, existing), FakeScraper(_scraped(1000, "out_of_stock")))

    assert existing.is_available is True
    assert (link.pending_available, link.pending_available_count) == (False, 1)
    channel.assert_not_called()


@pytest.mark.asyncio
async def testSecondOutOfStockScrapeInARowIsAnnounced():
    link, existing = _makeLink(), _inStock()
    uow = _uowWith(link, existing)

    await _run(uow, FakeScraper(_scraped(1000, "out_of_stock")))
    _, channel = await _run(uow, FakeScraper(_scraped(1000, "out_of_stock")))

    assert existing.is_available is False
    assert (link.pending_available, link.pending_available_count) == (None, 0)
    channel.assert_called_once()


@pytest.mark.asyncio
async def testFlipBackBeforeConfirmationForgetsIt():
    link, existing = _makeLink(), _inStock()
    uow = _uowWith(link, existing)

    await _run(uow, FakeScraper(_scraped(1000, "out_of_stock")))
    await _run(uow, FakeScraper(_scraped(1000, "in_stock")))
    _, channel = await _run(uow, FakeScraper(_scraped(1000, "out_of_stock")))

    assert existing.is_available is True
    assert link.pending_available_count == 1
    channel.assert_not_called()


@pytest.mark.asyncio
async def testConfirmationCanBeTurnedOff():
    link, existing = _makeLink(), _inStock()

    with patch.object(settings, "AVAILABILITY_CONFIRM_SCRAPES", 1):
        _, channel = await _run(
            _uowWith(link, existing), FakeScraper(_scraped(1000, "out_of_stock"))
        )

    assert existing.is_available is False
    channel.assert_called_once()
