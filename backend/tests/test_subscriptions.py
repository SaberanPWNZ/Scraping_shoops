from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.schemas.subscription import SubscriptionIn
from app.services.errors import NotFoundError
from app.services.notifications import personal
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    PriceChanged,
    RrpCrossed,
)
from app.services.notifications.personal import PersonalDigest
from app.services.subscription_service import SubscriptionService
from tests.fakes import FakeUow

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
LINK = LinkContext(
    item_id=1,
    item_name="Wacom",
    partner_id=2,
    partner_name="Rozetka",
    article="CTL-S",
    url="https://rozetka.com.ua/p1",
    rrp=Decimal("3000"),
)


class MemoryStore:
    def __init__(self):
        self.entries = []

    def push(self, entry):
        self.entries.append(entry)

    def drain(self):
        drained, self.entries = self.entries, []
        return drained


class MemoryIndex:
    def __init__(self, fail=False):
        self.chats = set()
        self.fail = fail

    def add(self, chat_id):
        if self.fail:
            raise ConnectionError("redis down")
        self.chats.add(chat_id)

    def pop_all(self):
        chats, self.chats = sorted(self.chats), set()
        return chats


def _digest(index=None):
    stores = {}
    digest = PersonalDigest(
        store_for=lambda chat: stores.setdefault(chat, MemoryStore()),
        index=index or MemoryIndex(),
        clock=lambda: NOW,
    )
    return digest, stores


def testSubscriptionNeedsExactlyOneTarget():
    for body in ({}, {"item_id": 1, "partner_id": 2}):
        with pytest.raises(ValidationError):
            SubscriptionIn(**body)
    assert SubscriptionIn(partner_id=2).only_rrp is False


@pytest.mark.asyncio
async def testSubscribeToAMissingTargetIsNotFound():
    service = SubscriptionService(FakeUow())
    with pytest.raises(NotFoundError):
        await service.subscribe(5, 1, None, False)
    with pytest.raises(NotFoundError):
        await service.subscribe(5, None, 2, False)


@pytest.mark.asyncio
async def testSubscribeCreatesOnceAndThenOnlyChangesTheMode():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, name="Wacom"))
    service = SubscriptionService(uow)

    created = await service.subscribe(5, 1, None, True)

    added = uow.subscriptions.add.call_args.args[0]
    assert (added.user_id, added.item_id, added.partner_id, added.only_rrp) == (5, 1, None, True)
    assert created.item_name == "Wacom"

    uow.subscriptions.add.reset_mock()
    uow.subscriptions.find = AsyncMock(return_value=added)
    await service.subscribe(5, 1, None, False)
    uow.subscriptions.add.assert_not_called()
    assert added.only_rrp is False


@pytest.mark.asyncio
async def testSomeoneElsesSubscriptionCannotBeRemoved():
    uow = FakeUow()
    uow.subscriptions.get_by_id = AsyncMock(return_value=SimpleNamespace(id=3, user_id=6))
    with pytest.raises(NotFoundError):
        await SubscriptionService(uow).unsubscribe(5, 3)
    uow.subscriptions.remove.assert_not_awaited()


@pytest.mark.asyncio
async def testPersonalDigestSendsEachChatItsOwnChanges():
    digest, stores = _digest()
    digest.add("100", PriceChanged(LINK, Decimal("3200"), Decimal("2700")))
    digest.add("200", AvailabilityChanged(LINK, True, False))
    send = AsyncMock(return_value=True)

    assert await digest.flush(send) == 2

    messages = {call.args[0]: call.args[1] for call in send.await_args_list}
    assert messages["100"].startswith("🔔") and "3200→2700" in messages["100"]
    assert "3200" not in messages["200"]
    assert all(store.entries == [] for store in stores.values())
    assert await digest.flush(send) == 0


@pytest.mark.asyncio
async def testRefusedPersonalDigestIsDropped():
    digest, stores = _digest()
    digest.add("100", PriceChanged(LINK, Decimal("3200"), Decimal("2700")))

    assert await digest.flush(AsyncMock(return_value=False)) == 0
    assert stores["100"].entries == []


async def _notify(event, chats, minutes=15, index=None):
    uow = FakeUow()
    uow.subscriptions.recipients = AsyncMock(return_value=chats)
    digest, stores = _digest(index)
    with (
        patch.object(personal, "PERSONAL_DIGEST", digest),
        patch.object(personal.telegram, "send_to_chat", new_callable=AsyncMock) as send,
        patch.object(personal.settings, "TELEGRAM_DIGEST_MINUTES", minutes),
        patch.object(personal.settings, "TELEGRAM_BOT_TOKEN", "t"),
    ):
        await personal.notify_subscribers(event, uow.factory())
    return uow, send, stores


@pytest.mark.asyncio
async def testSubscribersGetChangesThroughTheirDigest():
    uow, send, stores = await _notify(RrpCrossed(LINK, Decimal("2700"), True), ["100", "200"])

    uow.subscriptions.recipients.assert_awaited_once_with(1, 2, True)
    send.assert_not_awaited()
    assert [e["kind"] for e in stores["100"].entries] == ["rrp"]
    assert set(stores) == {"100", "200"}


@pytest.mark.asyncio
async def testPriceChangesSkipRrpOnlySubscriptions():
    uow, _, _ = await _notify(PriceChanged(LINK, Decimal("3200"), Decimal("2700")), [])
    uow.subscriptions.recipients.assert_awaited_once_with(1, 2, False)


@pytest.mark.asyncio
async def testSubscribersGetChangesAtOnceWhenDigestIsOffOrRedisIsDown():
    event = PriceChanged(LINK, Decimal("3200"), Decimal("2700"))
    for minutes, index in ((0, None), (15, MemoryIndex(fail=True))):
        _, send, _ = await _notify(event, ["100"], minutes, index)
        send.assert_awaited_once()
        assert send.await_args.args[0] == "100"
        assert "3200→2700" in send.await_args.args[1]
