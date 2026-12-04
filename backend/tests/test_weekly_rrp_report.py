import io
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from app.core.config import settings
from app.services import weekly_rrp_report
from app.services.festive import festive_season, is_new_year_season, new_year_greeting
from app.services.festive_card import HEIGHT, WIDTH, CardGift, gift_tone, render_card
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


def _uow_with_one_breach():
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
    return uow


@pytest.mark.asyncio
async def testReportSkipsPartnersWithoutLinksAndSendsToTheChannel(monkeypatch):
    monkeypatch.setattr(settings, "FESTIVE_THEME", "off")
    uow = _uow_with_one_breach()
    send, send_photo = AsyncMock(return_value=True), AsyncMock(return_value=True)

    sent = await WeeklyRrpReport(uow.factory(), send, lambda: NOW, send_photo).send()

    assert sent == 1
    text = send.await_args.args[0]
    assert "<b>Rozetka</b>: 1 порушення · тривають 1 · найглибше −10.0% Wacom" in text
    assert "Empty" not in text
    uow.item_history.partner_timeline.assert_awaited_once_with(1, SINCE)
    send_photo.assert_not_awaited()


@pytest.mark.parametrize(
    "day, season",
    [
        (date(2026, 11, 30), False),
        (date(2026, 12, 1), True),
        (date(2027, 1, 14), True),
        (date(2027, 1, 15), False),
    ],
)
def testNewYearSeasonRunsFromDecemberToMidJanuary(day, season):
    assert is_new_year_season(day) is season
    assert festive_season("auto", day) is season
    assert festive_season(" ON ", day) is True
    assert festive_season("off", day) is False


def testGreetingCountsDownAndThenCongratulates():
    assert new_year_greeting(date(2026, 12, 7)) == "До Нового року 25 днів!"
    assert new_year_greeting(date(2026, 12, 29)) == "До Нового року 3 дні!"
    assert new_year_greeting(date(2026, 12, 31)) == "Завтра Новий рік!"
    assert new_year_greeting(date(2027, 1, 3)) == "З Новим 2027 роком!"


def testFestiveReportWrapsPartnersAsGifts():
    weeks = [PartnerWeek("Citrus", []), PartnerWeek("Rozetka", [_violation("Wacom", -3)])]

    [message] = render_weekly_report(weeks, SINCE, NOW, festive=True)
    lines = message.split("\n")

    assert lines[0].startswith("🎄 <b>Порушення РРЦ за тиждень</b>")
    assert lines[1].startswith("🎁 <b>Rozetka</b>: 1 порушення")
    assert lines[-1] == "🎅 До Нового року 25 днів!"


@pytest.mark.asyncio
async def testFestiveSeasonSendsAGreetingCardBeforeTheText(monkeypatch):
    monkeypatch.setattr(settings, "FESTIVE_THEME", "auto")
    monkeypatch.setattr(weekly_rrp_report, "render_card", lambda gifts, period, greeting: b"png")
    calls = []
    send = AsyncMock(side_effect=lambda text: calls.append("text") or True)
    send_photo = AsyncMock(side_effect=lambda caption, card: calls.append("card") or True)

    sent = await WeeklyRrpReport(
        _uow_with_one_breach().factory(), send, lambda: NOW, send_photo
    ).send()

    assert sent == 1
    assert calls == ["card", "text"]
    caption, card = send_photo.await_args.args
    assert caption == "🎄 Порушення РРЦ за тиждень · 30.11–07.12"
    assert card == b"png"


@pytest.mark.asyncio
async def testBrokenCardDoesNotStopTheReport(monkeypatch):
    monkeypatch.setattr(settings, "FESTIVE_THEME", "on")
    monkeypatch.setattr(settings, "FESTIVE_CARD_FONT", "/nonexistent/font.ttf")
    send, send_photo = AsyncMock(return_value=True), AsyncMock(return_value=True)

    sent = await WeeklyRrpReport(
        _uow_with_one_breach().factory(), send, lambda: NOW, send_photo
    ).send()

    assert sent == 1
    send_photo.assert_not_awaited()


@pytest.mark.parametrize("count, tone", [(1, "light"), (2, "mid"), (3, "mid"), (4, "deep")])
def testGiftColourGrowsWithBreaches(count, tone):
    assert gift_tone(count) == tone


@pytest.mark.skipif(not Path(settings.FESTIVE_CARD_FONT).exists(), reason="card font not installed")
@pytest.mark.parametrize("count", [0, 3, 9])
def testCardIsAWidePng(count):
    gifts = [CardGift(f"Партнер з дуже довгою назвою {i}", i + 1) for i in range(count)]

    image = Image.open(io.BytesIO(render_card(gifts, "30.11–07.12", "До Нового року 25 днів!")))

    assert image.format == "PNG"
    assert image.size == (WIDTH, HEIGHT)
