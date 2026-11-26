import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.notifications import telegram
from app.services.notifications.bus import EventBus
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkFailing,
    PriceChanged,
    RrpCrossed,
)

CONTEXT = LinkContext(
    item_id=1,
    item_name="Wacom <Intuos>",
    partner_id=2,
    partner_name="Rozetka",
    article=None,
    url="https://rozetka.com.ua/p1/",
    rrp=Decimal("3000"),
)


class RecordingBus:
    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)


def testBusKeepsCallingHandlersWhenOneFails():
    bus = EventBus()
    calls = []

    async def broken(event):
        raise RuntimeError("boom")

    async def working(event):
        calls.append(event)

    bus.subscribe(LinkFailing, broken)
    bus.subscribe(LinkFailing, working)
    event = LinkFailing("https://x.ua", "reason", 3)
    asyncio.run(bus.publish(event))
    assert calls == [event]


@pytest.mark.parametrize(
    "event,audience",
    [
        (PriceChanged(CONTEXT, Decimal("3200"), Decimal("2699")), "channel"),
        (AvailabilityChanged(CONTEXT, True, False), "channel"),
        (RrpCrossed(CONTEXT, Decimal("2699"), below=True), "channel"),
        (LinkFailing(CONTEXT.url, "HTTP 403", 3), "admins"),
    ],
)
def testTelegramRoutesEventsToTheRightAudience(event, audience):
    bus = EventBus()
    telegram.register(bus)
    with (
        patch.object(telegram, "send_channel", new_callable=AsyncMock) as channel,
        patch.object(telegram, "send_admins", new_callable=AsyncMock) as admins,
    ):
        asyncio.run(bus.publish(event))
    sent, silent = (channel, admins) if audience == "channel" else (admins, channel)
    sent.assert_awaited_once()
    silent.assert_not_awaited()


def testPriceChangedMessageIsEscapedAndShowsRrp():
    text = telegram.format_price_changed(PriceChanged(CONTEXT, Decimal("3200"), Decimal("2699")))
    assert text.startswith("📉 <b>Rozetka</b> — Wacom &lt;Intuos&gt; | ")
    assert "3200 → 2699 ₴\n🔴 Нижче РРЦ (3000 ₴)" in text
    assert '<a href="https://rozetka.com.ua/p1/">' in text


@pytest.mark.asyncio
async def testLinkScrapeServicePublishesPriceChangeToInjectedBus():
    from app.services.link_scrape_service import LinkScrapeService
    from app.services.scraping.product_scraper import ScrapedProduct

    link = MagicMock(id=1, item_id=1, partner_id=2, partner_article="A1", consecutive_failures=0)
    link.partner_url = "https://shop.com/p"
    link.is_active = True
    existing = MagicMock(price=Decimal("1000"), is_available=True)
    result = MagicMock()
    result.scalar_one_or_none.return_value = existing
    result.scalars.return_value.all.return_value = []
    item = MagicMock(rrp_price=None)
    item.name = "Item"
    partner = MagicMock()
    partner.name = "Shop"
    db = AsyncMock()
    db.get = AsyncMock(side_effect=[link, item, partner])
    db.execute = AsyncMock(return_value=result)
    session = MagicMock()
    session.return_value.__aenter__ = AsyncMock(return_value=db)
    session.return_value.__aexit__ = AsyncMock(return_value=False)

    scraper = MagicMock()
    scraper.scrape = AsyncMock(
        return_value=ScrapedProduct(title="Item", price=900.0, availability="in_stock")
    )
    bus = RecordingBus()

    with patch("app.core.database.AsyncSessionLocal", session):
        await LinkScrapeService(bus, scraper_factory=lambda: scraper).run(1)

    assert [type(e).__name__ for e in bus.events] == ["PriceChanged"]
    assert bus.events[0].new_price == Decimal("900.0")
    assert existing.price == Decimal("900.0")
