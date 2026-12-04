from decimal import Decimal

from app.services.link_price_events import change_events
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    PriceChanged,
    RrpCrossed,
)

CONTEXT = LinkContext(
    item_id=1,
    item_name="Tablet",
    partner_id=2,
    partner_name="Shop",
    article=None,
    url="https://shop.example/1",
    rrp=Decimal("1000"),
)


def _events(old_price, price, old_available=True, is_available=True, context=CONTEXT):
    return change_events(
        context,
        None if old_price is None else Decimal(old_price),
        None if price is None else Decimal(price),
        old_available,
        is_available,
    )


def testFirstScrapeAnnouncesNothing():
    assert _events(None, "1200", old_available=None) == []


def testPriceChangeWhileInStockIsAnnounced():
    assert _events("1200", "1100") == [PriceChanged(CONTEXT, Decimal("1200"), Decimal("1100"))]


def testPriceChangeWhileOutOfStockIsSilent():
    assert _events("1200", "1100", old_available=False, is_available=False) == []


def testAvailabilityFlipIsAnnounced():
    assert _events("1200", "1200", old_available=True, is_available=False) == [
        AvailabilityChanged(CONTEXT, True, False)
    ]


def testPriceAppearingBelowRrpIsAnnounced():
    assert _events(None, "900", old_available=None) == [
        RrpCrossed(CONTEXT, Decimal("900"), below=True)
    ]


def testPriceAppearingAboveRrpIsSilent():
    assert _events(None, "1100", old_available=None) == []


def testRrpCrossingIsNotDoubledWithPriceChange():
    assert _events("1100", "900") == [PriceChanged(CONTEXT, Decimal("1100"), Decimal("900"))]


def testNoRrpMeansNoCrossing():
    context = LinkContext(**{**CONTEXT.__dict__, "rrp": None})
    assert _events(None, "1", old_available=None, context=context) == []
