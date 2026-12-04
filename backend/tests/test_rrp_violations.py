from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from app.services.rrp_violations import attach_evidence
from app.services.rrp_violations import rrp_violations as find_violations

T0 = datetime(2026, 11, 1, tzinfo=UTC)


def _at(hours):
    return T0 + timedelta(hours=hours)


def _item(item_id, rrp="100"):
    return SimpleNamespace(
        id=item_id,
        article=f"A{item_id}",
        name=f"Item {item_id}",
        rrp_price=Decimal(rrp) if rrp else None,
    )


def _price(price, available=True, checked=None):
    return SimpleNamespace(price=Decimal(price), is_available=available, last_checked=checked)


def _timeline(*records):
    return [
        (item_id, Decimal(price), available, _at(h)) for item_id, price, available, h in records
    ]


def rrp_violations(timeline, items, current, rrp_history=(), since=T0):
    return find_violations(timeline, rrp_history, items, current, since)


def _spans(found):
    return [(v.item_id, v.started_at, v.ended_at, v.min_price, v.max_deviation_pct) for v in found]


def testBreachRunsFromFirstCheapRecordToTheFirstFairOne():
    timeline = _timeline(
        (1, "110", True, 0),
        (1, "90", True, 1),
        (1, "80", True, 2),
        (1, "100", True, 5),
        (1, "95", True, 8),
    )
    found = rrp_violations(timeline, {1: _item(1)}, {1: _price("95")})

    assert _spans(found) == [
        (1, _at(8), None, Decimal("95"), -5.0),
        (1, _at(1), _at(5), Decimal("80"), -20.0),
    ]


def testOutOfStockEndsTheBreach():
    timeline = _timeline((1, "90", True, 0), (1, "90", False, 3))
    found = rrp_violations(timeline, {1: _item(1)}, {1: _price("90", available=False)})

    assert _spans(found) == [(1, _at(0), _at(3), Decimal("90"), -10.0)]


def testBreachEndsWhenTheCurrentPriceIsFairEvenWithoutHistory():
    timeline = _timeline((1, "90", True, 0))
    lost = _price("90", available=False, checked=_at(4))

    assert rrp_violations(timeline, {1: _item(1)}, {1: lost})[0].ended_at == _at(4)
    assert rrp_violations(timeline, {1: _item(1)}, {1: _price("90")})[0].ended_at is None


def testItemsWithoutRrpOrActiveLinkAreSkipped():
    timeline = _timeline((1, "10", True, 0), (2, "10", True, 0))

    assert rrp_violations(timeline, {1: _item(1, rrp=None)}, {}) == []


def testOngoingBreachesComeFirstThenNewestFirst():
    timeline = _timeline(
        (1, "90", True, 0),
        (1, "100", True, 1),
        (2, "90", True, 0),
        (3, "90", True, 2),
        (3, "100", True, 3),
    )
    items = {i: _item(i) for i in (1, 2, 3)}
    found = rrp_violations(timeline, items, {2: _price("90")})

    assert [(v.item_id, v.started_at) for v in found] == [(2, _at(0)), (3, _at(2)), (1, _at(0))]


def testRrpChangesOpenAndCloseBreachesWithoutANewPrice():
    timeline = _timeline((1, "90", True, 0))
    history = [
        (1, _at(-100), Decimal("80")),
        (1, _at(2), Decimal("100")),
        (1, _at(5), Decimal("85")),
    ]
    found = rrp_violations(timeline, {1: _item(1, rrp="85")}, {1: _price("90")}, history)

    assert _spans(found) == [(1, _at(2), _at(5), Decimal("90"), -10.0)]
    assert found[0].rrp == Decimal("100")


def testDeepestPointUsesTheRrpInForceThen():
    timeline = _timeline((1, "90", True, 0), (1, "95", True, 2))
    history = [(1, _at(-1), Decimal("100")), (1, _at(1), Decimal("150"))]
    found = rrp_violations(timeline, {1: _item(1, rrp="150")}, {1: _price("95")}, history)

    assert [(v.min_price, v.rrp, v.max_deviation_pct) for v in found] == [
        (Decimal("90"), Decimal("150"), -40.0)
    ]


def testBreachesThatEndedBeforeThePeriodAreLeftOut():
    timeline = _timeline((1, "90", True, -10), (1, "100", True, -5), (1, "90", True, 1))
    found = rrp_violations(timeline, {1: _item(1)}, {1: _price("90")})

    assert [v.started_at for v in found] == [_at(1)]


def testEachBreachGetsTheFirstPageCapturedDuringIt():
    timeline = _timeline((1, "90", True, 0), (1, "100", True, 3), (1, "80", True, 5))
    found = rrp_violations(timeline, {1: _item(1)}, {1: _price("80")})
    evidence = [(10, 1, _at(0)), (11, 1, _at(1)), (12, 1, _at(4)), (13, 1, _at(6)), (14, 2, _at(5))]

    with_pages = attach_evidence(found, evidence)

    assert [(v.started_at, v.evidence_id) for v in with_pages] == [(_at(5), 13), (_at(0), 10)]
