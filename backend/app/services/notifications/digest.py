import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from app.core import redis as redis_client
from app.core.config import settings
from app.services.notifications.events import AvailabilityChanged, PriceChanged, RrpCrossed
from app.services.notifications.text import (
    TELEGRAM_MAX_LEN,
    availability_text,
    chunk_lines,
    money,
    price_arrow,
    rrp_status,
    rrp_tail,
)

logger = logging.getLogger(__name__)

ChannelEvent = PriceChanged | AvailabilityChanged | RrpCrossed

DIGEST_KEY = "telegram:channel_digest"


def to_entry(event: ChannelEvent, at: datetime) -> dict:
    link = event.link
    entry = {
        "at": at.timestamp(),
        "item_id": link.item_id,
        "item": link.item_name,
        "partner_id": link.partner_id,
        "partner": link.partner_name,
        "rrp": str(link.rrp) if link.rrp is not None else None,
    }
    if isinstance(event, PriceChanged):
        entry.update(kind="price", old=str(event.old_price), new=str(event.new_price))
    elif isinstance(event, AvailabilityChanged):
        entry.update(kind="availability", old=event.old_available, new=event.new_available)
    else:
        entry.update(kind="rrp", price=str(event.price))
    return entry


@dataclass
class _Change:
    partner: str
    old_price: Decimal | None = None
    new_price: Decimal | None = None
    old_available: bool | None = None
    new_available: bool | None = None
    rrp_price: Decimal | None = None

    def apply(self, entry: dict) -> None:
        if entry["kind"] == "price":
            if self.old_price is None:
                self.old_price = Decimal(entry["old"])
            self.new_price = Decimal(entry["new"])
        elif entry["kind"] == "availability":
            if self.old_available is None:
                self.old_available = entry["old"]
            self.new_available = entry["new"]
        else:
            self.rrp_price = Decimal(entry["price"])

    def line(self, rrp: Decimal | None) -> str | None:
        partner = escape(self.partner)
        parts = []
        if self.old_price is not None and self.old_price != self.new_price:
            arrow = price_arrow(self.old_price, self.new_price)
            prices = f"{money(self.old_price)}→{money(self.new_price)}"
            parts.append(f"{arrow} {partner} {prices}{rrp_tail(self.new_price, rrp)}")
        elif self.rrp_price is not None and (status := rrp_status(self.rrp_price, rrp)):
            parts.append(f"{status[0]} {partner} {money(self.rrp_price)} {status[1]}")
        if self.old_available is not None and self.old_available != self.new_available:
            status = availability_text(self.new_available).replace(" ", "")
            parts.append(status if parts else f"📦 {partner} {status}")
        return " ".join(parts) or None


def render_digest(entries: list[dict], now: datetime, title: str = "📊") -> list[str]:
    if not entries:
        return []
    items: dict[int, dict] = {}
    for entry in sorted(entries, key=lambda e: e["at"]):
        item = items.setdefault(entry["item_id"], {"name": entry["item"], "changes": {}})
        item["name"] = entry["item"]
        item["rrp"] = Decimal(entry["rrp"]) if entry["rrp"] else None
        change = item["changes"].setdefault(entry["partner_id"], _Change(partner=entry["partner"]))
        change.apply(entry)

    zone = ZoneInfo(settings.TIMEZONE)
    start = datetime.fromtimestamp(min(e["at"] for e in entries), UTC).astimezone(zone)
    lines = [f"{title} {start:%H:%M}–{now.astimezone(zone):%H:%M}"]
    blocks = 0
    for item in sorted(items.values(), key=lambda i: i["name"].casefold()):
        changes = sorted(item["changes"].values(), key=lambda c: c.partner.casefold())
        rendered = [line for c in changes if (line := c.line(item["rrp"]))]
        if not rendered:
            continue
        rrp = f" (РРЦ {money(item['rrp'])})" if item["rrp"] else ""
        lines += [f"<b>{escape(item['name'])}</b>{rrp}", *rendered]
        blocks += 1
    return chunk_lines(lines, TELEGRAM_MAX_LEN) if blocks else []


class RedisDigestStore:
    def __init__(self, key: str = DIGEST_KEY):
        self._key = key

    def push(self, entry: dict) -> None:
        r = redis_client.get_redis()
        try:
            pipe = r.pipeline(transaction=True)
            pipe.rpush(self._key, json.dumps(entry))
            pipe.ltrim(self._key, -settings.TELEGRAM_DIGEST_MAX_ENTRIES, -1)
            pipe.execute()
        finally:
            r.close()

    def drain(self) -> list[dict]:
        r = redis_client.get_redis()
        try:
            pipe = r.pipeline(transaction=True)
            pipe.lrange(self._key, 0, -1)
            pipe.delete(self._key)
            raw, _ = pipe.execute()
        finally:
            r.close()
        return [json.loads(item) for item in raw]

    def restore(self, entries: list[dict]) -> None:
        if not entries:
            return
        r = redis_client.get_redis()
        try:
            r.lpush(self._key, *[json.dumps(e) for e in reversed(entries)])
        finally:
            r.close()


Sender = Callable[[str], Awaitable[bool]]


class ChannelDigest:
    def __init__(self, store=None, clock: Callable[[], datetime] | None = None):
        self._store = store or RedisDigestStore()
        self._clock = clock or (lambda: datetime.now(UTC))

    def add(self, event: ChannelEvent) -> bool:
        try:
            self._store.push(to_entry(event, self._clock()))
            return True
        except Exception as exc:
            logger.warning("channel digest: redis unavailable, sending at once: %s", exc)
            return False

    async def flush(self, send: Sender) -> int:
        entries = self._store.drain()
        messages = render_digest(entries, self._clock())
        sent = 0
        for message in messages:
            if await send(message):
                sent += 1
            elif sent == 0:
                self._store.restore(entries)
                logger.warning("channel digest: telegram refused, %d changes kept", len(entries))
                return 0
        return sent
