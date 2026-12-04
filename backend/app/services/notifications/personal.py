import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from app.core import redis as redis_client
from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications import telegram
from app.services.notifications.digest import RedisDigestStore, render_digest, to_entry
from app.services.notifications.events import AvailabilityChanged, PriceChanged, RrpCrossed

logger = logging.getLogger(__name__)

PERSONAL_DIGEST_KEY = "telegram:personal_digest:{}"
PERSONAL_DIGEST_CHATS = "telegram:personal_digest:chats"
PERSONAL_TITLE = "🔔"

_FORMATTERS = {
    PriceChanged: telegram.format_price_changed,
    AvailabilityChanged: telegram.format_availability_changed,
    RrpCrossed: telegram.format_rrp_crossed,
}


class RedisChatIndex:
    def __init__(self, key: str = PERSONAL_DIGEST_CHATS):
        self._key = key

    def add(self, chat_id: str) -> None:
        r = redis_client.get_redis()
        try:
            r.sadd(self._key, chat_id)
        finally:
            r.close()

    def pop_all(self) -> list[str]:
        r = redis_client.get_redis()
        try:
            pipe = r.pipeline(transaction=True)
            pipe.smembers(self._key)
            pipe.delete(self._key)
            members, _ = pipe.execute()
        finally:
            r.close()
        return sorted(m.decode() if isinstance(m, bytes) else m for m in members)


def _redis_store(chat_id: str) -> RedisDigestStore:
    return RedisDigestStore(PERSONAL_DIGEST_KEY.format(chat_id))


ChatSender = Callable[[str, str], Awaitable[bool]]


class PersonalDigest:
    def __init__(self, store_for=_redis_store, index=None, clock=None):
        self._store_for = store_for
        self._index = index or RedisChatIndex()
        self._clock = clock or (lambda: datetime.now(UTC))

    def add(self, chat_id: str, event) -> bool:
        try:
            self._store_for(chat_id).push(to_entry(event, self._clock()))
            self._index.add(chat_id)
            return True
        except Exception as exc:
            logger.warning("personal digest: redis unavailable, sending at once: %s", exc)
            return False

    async def flush(self, send: ChatSender) -> int:
        sent = 0
        for chat_id in self._index.pop_all():
            entries = self._store_for(chat_id).drain()
            for message in render_digest(entries, self._clock(), PERSONAL_TITLE):
                # A personal chat usually refuses for good (bot blocked), so nothing is kept.
                if not await send(chat_id, message):
                    logger.warning(
                        "personal digest to %s dropped %d changes", chat_id, len(entries)
                    )
                    break
                sent += 1
        return sent


PERSONAL_DIGEST = PersonalDigest()


def _digest_enabled() -> bool:
    return settings.TELEGRAM_DIGEST_MINUTES > 0


async def notify_subscribers(event, uow_factory: Callable[[], UnitOfWork] = UnitOfWork) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    link = event.link
    async with uow_factory() as uow:
        chats = await uow.subscriptions.recipients(
            link.item_id, link.partner_id, isinstance(event, RrpCrossed)
        )
    for chat_id in chats:
        if _digest_enabled() and PERSONAL_DIGEST.add(chat_id, event):
            continue
        await telegram.send_to_chat(chat_id, _FORMATTERS[type(event)](event))


async def flush_personal_digests() -> int:
    return await PERSONAL_DIGEST.flush(telegram.send_to_chat)


def register(bus) -> None:
    for event_type in _FORMATTERS:
        bus.subscribe(event_type, notify_subscribers)
