from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.rrp_violations import RrpViolation
from app.services.weekly_rrp_report import (
    PartnerWeek,
    WeeklyRrpReport,
    render_weekly_report,
    violations_word,
)
from tests.fakes import FakeUow

NOW = datetime(2026, 12, 7, 7, 0, tzinfo=UTC)
SINCE = NOW - timedelta(days=7)


def _violation(name, pct, ongoing=False):
    return RrpViolation(
        item_id=1,
        article=None,
        name=name,
        rrp=Decimal("100"),
        min_price=Decimal(100 + pct),
        max_deviation_pct=float(pct),
        started_at=SINCE,
        ended_at=None if ongoing else NOW,
    )


@pytest.mark.parametrize(
    "count, word",
    [(1, "порушення"), (3, "порушення"), (5, "порушень"), (11, "порушень"), (21, "порушення")],
)
def testViolationsWordAgreesWithTheCount(count, word):
    assert violations_word(count) == word


def testReportListsWorstPartnersFirstAndThenCleanOnes():
    weeks = [
        PartnerWeek("Citrus", []),
        PartnerWeek("Rozetka", [_violation("XP-Pen <Deco>", -3)]),
        PartnerWeek(
            "Епіцентр",
            [_violation("Wacom", -18, ongoing=True), _violation("Huion", -5)],
        ),
    ]

    [message] = render_weekly_report(weeks, SINCE, NOW)
    lines = message.split("\n")

    assert lines[0] == "📉 <b>Порушення РРЦ за тиждень</b> · 30.11–07.12"
    assert lines[1] == "<b>Епіцентр</b>: 2 порушення · тривають 1 · найглибше −18.0% Wacom"
    assert lines[2] == "<b>Rozetka</b>: 1 порушення · найглибше −3.0% XP-Pen &lt;Deco&gt;"
    assert lines[3] == "✅ Без порушень: Citrus"


def testQuietWeekIsStillReported():
    [message] = render_weekly_report([PartnerWeek("Citrus", [])], SINCE, NOW)
    assert "Жоден партнер" in message
    assert render_weekly_report([], SINCE, NOW) == []


@pytest.mark.asyncio
async def testReportSkipsPartnersWithoutLinksAndSendsToTheChannel():
    uow = FakeUow()
    partners = [SimpleNamespace(id=1, name="Rozetka"), SimpleNamespace(id=2, name="Empty")]
    uow.partners.get_active_partners = AsyncMock(return_value=partners)
    item = SimpleNamespace(id=10, article="A", name="Wacom", rrp_price=Decimal("100"))
    price = SimpleNamespace(price=Decimal("90"), is_available=True, last_checked=NOW)
    uow.links.active_for_partner = AsyncMock(
        side_effect=lambda pid: [(SimpleNamespace(), item, price)] if pid == 1 else []
    )
    uow.item_history.partner_timeline = AsyncMock(
        return_value=[(10, Decimal("90"), True, NOW - timedelta(days=2))]
    )
    uow.items.rrp_history = AsyncMock(return_value=[])
    send = AsyncMock(return_value=True)

    sent = await WeeklyRrpReport(uow.factory(), send, lambda: NOW).send()

    assert sent == 1
    text = send.await_args.args[0]
    assert "<b>Rozetka</b>: 1 порушення · тривають 1 · найглибше −10.0% Wacom" in text
    assert "Empty" not in text
    uow.item_history.partner_timeline.assert_awaited_once_with(1, SINCE)
