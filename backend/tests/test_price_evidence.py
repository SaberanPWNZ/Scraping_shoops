import gzip
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.services.errors import NotFoundError
from app.services.price_evidence import PriceEvidenceService, capture_evidence
from tests.fakes import FakeUow

LINK = SimpleNamespace(id=7, item_id=1, partner_id=2, partner_url="https://shop.ua/p/1")
RRP = Decimal("100")


async def _capture(uow, price="90", available=True, was_below=False, page="<html>ok</html>"):
    return await capture_evidence(
        uow, LINK, RRP, Decimal(price) if price else None, available, was_below, page
    )


@pytest.mark.asyncio
async def testNewBreachKeepsTheCompressedPage():
    uow = FakeUow()

    assert await _capture(uow) is True

    evidence = uow.evidence.add.call_args.args[0]
    assert gzip.decompress(evidence.page_gz) == b"<html>ok</html>"
    assert (evidence.item_id, evidence.partner_id, evidence.link_id) == (1, 2, 7)
    assert (evidence.price, evidence.rrp_price, evidence.page_size) == (Decimal("90"), RRP, 15)
    uow.evidence.latest_price.assert_not_awaited()


@pytest.mark.parametrize(
    ("price", "available", "page"),
    [
        ("100", True, "<html/>"),
        ("90", False, "<html/>"),
        (None, True, "<html/>"),
        ("90", True, None),
    ],
)
@pytest.mark.asyncio
async def testNothingIsKeptWithoutABreachOrAPage(price, available, page):
    uow = FakeUow()

    assert await _capture(uow, price, available, page=page) is False
    uow.evidence.add.assert_not_called()


@pytest.mark.asyncio
async def testOngoingBreachKeepsOnlyANewPrice():
    uow = FakeUow()
    uow.evidence.latest_price = AsyncMock(return_value=Decimal("90"))

    assert await _capture(uow, "90", was_below=True) is False
    assert await _capture(uow, "85", was_below=True) is True
    uow.evidence.latest_price = AsyncMock(return_value=None)
    assert await _capture(uow, "90", was_below=True) is True


@pytest.mark.asyncio
async def testLargePagesAreCut(monkeypatch):
    monkeypatch.setattr(settings, "PRICE_EVIDENCE_MAX_KB", 1)
    uow = FakeUow()

    await _capture(uow, page="x" * 5000)

    assert uow.evidence.add.call_args.args[0].page_size == 1024


@pytest.mark.asyncio
async def testDownloadNamesTheFileAfterShopArticleAndTime():
    uow = FakeUow()
    uow.evidence.get_by_id = AsyncMock(
        return_value=SimpleNamespace(
            partner_id=2,
            item_id=1,
            captured_at=datetime(2026, 12, 4, 10, 5, tzinfo=UTC),
            page_gz=gzip.compress(b"<html/>"),
        )
    )
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(slug="rozetka"))
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(article="CTL 472/K"))

    page = await PriceEvidenceService(uow).download(5)

    assert page.filename == "rozetka-CTL-472-K-20261204-1005.html"
    assert page.content == b"<html/>"


@pytest.mark.asyncio
async def testDownloadOfAMissingPageIsNotFound():
    with pytest.raises(NotFoundError):
        await PriceEvidenceService(FakeUow()).download(5)


@pytest.mark.asyncio
async def testPurgeHonoursRetention(monkeypatch):
    now = datetime(2026, 12, 4, tzinfo=UTC)
    uow = FakeUow()
    uow.evidence.purge_before = AsyncMock(return_value=3)
    monkeypatch.setattr(settings, "PRICE_EVIDENCE_RETENTION_DAYS", 10)

    assert await PriceEvidenceService(uow).purge_expired(now) == 3
    uow.evidence.purge_before.assert_awaited_once_with(now - timedelta(days=10))

    monkeypatch.setattr(settings, "PRICE_EVIDENCE_RETENTION_DAYS", 0)
    assert await PriceEvidenceService(uow).purge_expired(now) == 0
