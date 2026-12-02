from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest

from app.services.notifications import telegram
from app.services.notifications.bus import EventBus
from app.services.notifications.digest import ChannelDigest, render_digest, to_entry
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    PriceChanged,
    RrpCrossed,
)
from app.services.notifications.text import chunk_lines, money, rrp_status, subject

NOW = datetime(2026, 12, 2, 12, 15, tzinfo=UTC)


def _link(item_id=1, item="Wacom <Intuos>", partner_id=2, partner="Rozetka", rrp="3000"):
    return LinkContext(
        item_id=item_id,
        item_name=item,
        partner_id=partner_id,
        partner_name=partner,
        article=None,
        url=f"https://shop{partner_id}.ua/p{item_id}?a=1&b=2",
        rrp=Decimal(rrp) if rrp else None,
    )


def _entry(event, minutes_ago=5):
    return to_entry(event, NOW - timedelta(minutes=minutes_ago))


class MemoryStore:
    def __init__(self, fail=False):
        self.entries = []
        self.fail = fail

    def push(self, entry):
        if self.fail:
            raise ConnectionError("redis down")
        self.entries.append(entry)

    def drain(self):
        drained, self.entries = self.entries, []
        return drained

    def restore(self, entries):
        self.entries = entries + self.entries


def testMoneyDropsZeroCents():
    assert money(Decimal("1234567.00")) == "1234567"
    assert money(Decimal("99.5")) == "99.50"


@pytest.mark.parametrize(
    "price,expected",
    [
        ("2700", ("🔴", "−10%")),
        ("3150", ("🟡", "+5%")),
        ("3000", ("🟢", "=РРЦ")),
        ("2999", ("🔴", "−&lt;1%")),
    ],
)
def testRrpStatusShowsDeviation(price, expected):
    assert rrp_status(Decimal(price), Decimal("3000")) == expected


def testSubjectPrefersTitleAndFallsBackToHost():
    assert subject("Shop <b> · Wacom", "https://www.shop.ua/p") == "Shop &lt;b&gt; · Wacom"
    assert subject("", "https://www.shop.ua/p?a=1") == "shop.ua"


def testChunkLinesSplitsOnlyBetweenLines():
    chunks = chunk_lines(["a" * 6, "b" * 6, "c" * 6], max_len=14)
    assert chunks == ["aaaaaa\nbbbbbb", "cccccc"]


def testDigestMergesChangesOfOneLinkIntoOneLine():
    link = _link()
    entries = [
        _entry(PriceChanged(link, Decimal("3200"), Decimal("3100")), 12),
        _entry(AvailabilityChanged(link, False, True), 8),
        _entry(PriceChanged(link, Decimal("3100"), Decimal("2700")), 3),
    ]
    [message] = render_digest(entries, NOW)
    assert message.splitlines() == [
        "📊 14:03–14:15",
        "<b>Wacom &lt;Intuos&gt;</b> (РРЦ 3000)",
        "📉 Rozetka 3200→2700 🔴−10% 🟢є",
    ]
    assert "<a " not in message


def testDigestSkipsChangesThatCancelOut():
    link = _link()
    entries = [
        _entry(PriceChanged(link, Decimal("3000"), Decimal("2900"))),
        _entry(PriceChanged(link, Decimal("2900"), Decimal("3000"))),
        _entry(AvailabilityChanged(link, True, False)),
        _entry(AvailabilityChanged(link, False, True)),
    ]
    assert render_digest(entries, NOW) == []
    assert render_digest([], NOW) == []


def testDigestGroupsByItemAndSortsPartners():
    entries = [
        _entry(PriceChanged(_link(2, "Bosch", 3, "Foxtrot", None), Decimal("10"), Decimal("12"))),
        _entry(AvailabilityChanged(_link(1, "Wacom", 4, "Epicentr"), True, False)),
        _entry(RrpCrossed(_link(1, "Wacom", 2, "Rozetka"), Decimal("2850"), below=True)),
    ]
    lines = render_digest(entries, NOW)[0].splitlines()
    assert lines[1:] == [
        "<b>Bosch</b>",
        "📈 Foxtrot 10→12",
        "<b>Wacom</b> (РРЦ 3000)",
        "📦 Epicentr 🔴немає",
        "🔴 Rozetka 2850 −5%",
    ]


def testLongDigestIsSplitUnderTelegramLimit():
    entries = [
        _entry(PriceChanged(_link(i, f"Item {i:03}" + "x" * 80), Decimal("100"), Decimal("90")))
        for i in range(120)
    ]
    messages = render_digest(entries, NOW)
    assert len(messages) > 1
    assert all(len(m) <= 4000 for m in messages)
    assert messages[0].startswith("📊") and not messages[1].startswith("📊")
    assert sum(m.count("<b>Item") for m in messages) == 120


async def testFlushSendsAndEmptiesTheStore():
    store = MemoryStore()
    digest = ChannelDigest(store, clock=lambda: NOW)
    digest.add(PriceChanged(_link(), Decimal("3200"), Decimal("2700")))
    send = AsyncMock(return_value=True)

    assert await digest.flush(send) == 1
    assert store.entries == []
    assert "3200→2700" in send.await_args.args[0]


async def testFlushKeepsChangesWhenTelegramRefuses():
    store = MemoryStore()
    digest = ChannelDigest(store, clock=lambda: NOW)
    digest.add(PriceChanged(_link(), Decimal("3200"), Decimal("2700")))

    assert await digest.flush(AsyncMock(return_value=False)) == 0
    assert len(store.entries) == 1


async def _publish(event, store, minutes=15):
    bus = EventBus()
    telegram.register(bus)
    with (
        patch.object(telegram, "CHANNEL_DIGEST", ChannelDigest(store, clock=lambda: NOW)),
        patch.object(telegram, "send_channel", new_callable=AsyncMock) as channel,
        patch.object(telegram.settings, "TELEGRAM_DIGEST_MINUTES", minutes),
        patch.object(telegram.settings, "TELEGRAM_BOT_TOKEN", "t"),
        patch.object(telegram.settings, "TELEGRAM_CHAT_ID", "-100"),
    ):
        await bus.publish(event)
    return channel


async def testChannelEventsGoToTheDigestWhenEnabled():
    store = MemoryStore()
    channel = await _publish(AvailabilityChanged(_link(), True, False), store)
    channel.assert_not_awaited()
    assert store.entries[0]["kind"] == "availability"


async def testChannelEventsAreSentAtOnceWhenDigestIsOffOrRedisIsDown():
    event = PriceChanged(_link(), Decimal("3200"), Decimal("2700"))
    for store, minutes in ((MemoryStore(), 0), (MemoryStore(fail=True), 15)):
        channel = await _publish(event, store, minutes)
        channel.assert_awaited_once()
        assert store.entries == []
