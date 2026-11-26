from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.notifications import telegram
from tests.fakes import FakeScraper, FakeUow
from app.services.notifications.bus import EventBus
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkFailing,
    PriceChanged,
    RrpCrossed,
    UserRegistered,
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


async def testBusKeepsCallingHandlersWhenOneFails():
    bus = EventBus()
    calls = []

    async def broken(event):
        raise RuntimeError("boom")

    async def working(event):
        calls.append(event)

    bus.subscribe(LinkFailing, broken)
    bus.subscribe(LinkFailing, working)
    event = LinkFailing("https://x.ua", "reason", 3)
    await bus.publish(event)
    assert calls == [event]


@pytest.mark.parametrize(
    "event,audience",
    [
        (PriceChanged(CONTEXT, Decimal("3200"), Decimal("2699")), "channel"),
        (AvailabilityChanged(CONTEXT, True, False), "channel"),
        (RrpCrossed(CONTEXT, Decimal("2699"), below=True), "channel"),
        (LinkFailing(CONTEXT.url, "HTTP 403", 3), "admins"),
        (UserRegistered("a@b.ua", None, None), "superusers"),
    ],
)
async def testTelegramRoutesEventsToTheRightAudience(event, audience):
    bus = EventBus()
    telegram.register(bus)
    senders = {name: AsyncMock() for name in ("channel", "admins", "superusers")}
    with (
        patch.object(telegram, "send_channel", senders["channel"]),
        patch.object(telegram, "send_admins", senders["admins"]),
        patch.object(telegram, "send_superusers", senders["superusers"]),
    ):
        await bus.publish(event)
    for name, sender in senders.items():
        assert sender.await_count == (1 if name == audience else 0), name


def testUserRegisteredMessageIsEscaped():
    text = telegram.format_user_registered(UserRegistered("<x>@b.ua", "", None))
    assert "📧 &lt;x&gt;@b.ua" in text
    assert "👤 —" in text and "📱 —" in text


@pytest.mark.parametrize("include_staff", [True, False])
async def testRecipientsMergeEnvAdminsWithDatabaseUsers(include_staff):
    uow = FakeUow()
    uow.users.admin_telegram_ids = AsyncMock(return_value=["111"])

    with (
        patch.object(telegram, "UnitOfWork", uow.factory()),
        patch.object(type(telegram.settings), "telegram_admin_ids_list", [42]),
    ):
        ids = await telegram._recipients(include_staff)

    assert ids == {"42", "111"}
    uow.users.admin_telegram_ids.assert_awaited_once_with(include_staff)


@pytest.mark.parametrize("include_staff", [True, False])
async def testAdminTelegramIdsQueryLimitsRoles(include_staff):
    from sqlalchemy.dialects import postgresql

    from app.infrastructure.repositories.user_repository import UserRepository

    result = MagicMock()
    result.all.return_value = [("111",), (None,)]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    ids = await UserRepository(db).admin_telegram_ids(include_staff)

    sql = str(db.execute.await_args.args[0].compile(dialect=postgresql.dialect()))
    assert "is_superuser" in sql and "is_active" in sql
    assert ("is_staff" in sql) == include_staff
    assert ids == ["111"]


def testPriceChangedMessageIsEscapedAndShowsRrp():
    text = telegram.format_price_changed(PriceChanged(CONTEXT, Decimal("3200"), Decimal("2699")))
    assert text.startswith("📉 <b>Rozetka</b> — Wacom &lt;Intuos&gt; | ")
    assert "3200 → 2699 ₴\n🔴 Нижче РРЦ (3000 ₴)" in text
    assert '<a href="https://rozetka.com.ua/p1/">' in text


@pytest.mark.asyncio
async def testLinkScrapeServicePublishesPriceChangeToInjectedBus():
    from types import SimpleNamespace

    from app.services.link_scrape_service import LinkScrapeService
    from app.services.scraping.product_scraper import ScrapedProduct

    link = SimpleNamespace(
        id=1,
        item_id=1,
        partner_id=2,
        partner_article="A1",
        partner_url="https://shop.com/p",
        is_active=True,
        consecutive_failures=0,
    )
    existing = SimpleNamespace(price=Decimal("1000"), is_available=True)
    uow = FakeUow()
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=existing)
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(name="Item", rrp_price=None))
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(name="Shop"))
    scraper = FakeScraper(ScrapedProduct(title="Item", price=900.0, availability="in_stock"))
    bus = RecordingBus()

    await LinkScrapeService(bus, scraper_factory=lambda: scraper, uow_factory=uow.factory()).run(1)

    assert [type(e).__name__ for e in bus.events] == ["PriceChanged"]
    assert bus.events[0].new_price == Decimal("900.0")
    assert existing.price == Decimal("900.0")
