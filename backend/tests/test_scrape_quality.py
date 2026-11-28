from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.scrape_quality import summarize_extraction_quality
from app.services.scraping.models import ScrapedProduct, extractor_name
from app.services.scraping.normalize import normalize_availability
from tests.fakes import FakeScraper
from tests.test_worker import _makeLink, _run, _uowWith, fakeRedis  # noqa: F401


def _link(extractor="jsonld", availability="in_stock"):
    return SimpleNamespace(last_extractor=extractor, last_availability=availability)


def _signs(links=None, prices=()):
    problems = summarize_extraction_quality({"shop": links or []}, [("shop", *p) for p in prices])
    return problems[0]["signs"] if problems else []


def testCleanShopRaisesNothing():
    links = [_link() for _ in range(40)] + [_link(availability="out_of_stock")] * 10
    prices = [(Decimal(1000 + i), True, Decimal(1000 + i)) for i in range(40)]
    assert _signs(links, prices) == []


def testUnrecognizedStatusOnTenthOfLinks():
    links = [_link() for _ in range(18)] + [_link(availability="unknown")] * 2
    assert "наявність не розпізнано: 2 з 20" in _signs(links)
    assert _signs([_link() for _ in range(30)] + [_link(availability="unknown")] * 2) == []


def testFallbackToGenericCssWhenShopUsuallyHasJsonLd():
    links = [_link() for _ in range(30)] + [_link("css", "unknown")] * 16
    signs = _signs(links)
    assert any("jsonld → css/meta): 16 з 46" in s for s in signs)


def testCssShopIsNotAFallback():
    assert _signs([_link("css") for _ in range(26)]) == []


def testSamePriceOnItemsWithFarApartRrp():
    prices = [
        (Decimal("1999"), False, Decimal("188899")),
        (Decimal("1999"), False, Decimal("142759")),
        (Decimal("1999"), False, Decimal("37599")),
        (Decimal("1999"), False, Decimal("6199")),
    ]
    assert "однакова ціна 1999 ₴ у 4 товарів з різною РРЦ" in _signs(prices=prices)


def testSamePriceOnSimilarItemsIsFine():
    prices = [(Decimal("759"), True, Decimal("759"))] * 4
    assert _signs(prices=prices) == []


def testManyInStockPricesFarFromRrp():
    prices = [(Decimal("100"), True, Decimal("1000"))] * 3 + [
        (Decimal("1000"), True, Decimal("1000"))
    ] * 7
    assert "ціна далеко від РРЦ: 3 з 10 товарів у наявності" in _signs(prices=prices)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("https://schema.org/Discontinued", "out_of_stock"),
        ("https://schema.org/SoldOut", "out_of_stock"),
        ("https://schema.org/BackOrder", "preorder"),
        ("https://schema.org/LimitedAvailability", "in_stock"),
    ],
)
def testSchemaOrgStatusesAreKnown(value, expected):
    assert normalize_availability(value) == expected


def testExtractorNameFromSourceOrJsonLd():
    assert extractor_name(ScrapedProduct(title="t", raw_data={"source": "css"})) == "css"
    assert extractor_name(ScrapedProduct(title="t", raw_data={"@type": "Product"})) == "jsonld"
    assert extractor_name(ScrapedProduct(title="t")) == "unknown"


@pytest.mark.asyncio
async def testPageWithNeitherPriceNorStatusIsAFailureNotOutOfStock():
    link = _makeLink()
    existing = SimpleNamespace(price=Decimal("2399"), is_available=True, last_checked=None)
    uow = _uowWith(link, existing)
    scraped = ScrapedProduct(title="Comfy", price=None, availability="unknown")

    await _run(uow, FakeScraper(scraped))

    assert existing.is_available is True and existing.price == Decimal("2399")
    assert link.consecutive_failures == 1
    uow.item_history.add.assert_not_called()


@pytest.mark.asyncio
async def testSuccessfulScrapeRemembersHowThePageWasParsed():
    link = _makeLink()
    uow = _uowWith(link, SimpleNamespace(price=Decimal("1"), is_available=True, last_checked=None))
    scraped = ScrapedProduct(
        title="Wo", price=None, availability="out_of_stock", raw_data={"source": "wo_sold"}
    )

    await _run(uow, FakeScraper(scraped))

    assert (link.last_extractor, link.last_availability) == ("wo_sold", "out_of_stock")
