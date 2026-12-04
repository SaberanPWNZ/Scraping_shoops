# parse_mode=HTML: every value from a shop page, a user or the DB must go through escape().
import logging
import re
from datetime import UTC, datetime
from html import escape

import httpx

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications.digest import ChannelDigest
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkDisabled,
    LinkFailing,
    LinkRecovered,
    PriceChanged,
    PriceRejected,
    RrpCrossed,
    ShopParserBroken,
    ShopParserRecovered,
    UserRegistered,
)
from app.services.notifications.text import (
    availability_text,
    money,
    plain_text,
    price_arrow,
    rrp_status,
    rrp_tail,
    subject,
)

logger = logging.getLogger(__name__)


async def send_to_chat(chat_id: str, text: str) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN or not chat_id:
        return False
    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": True},
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(api_url, json=payload)
            if response.status_code == 400 and "parse entities" in response.text:
                logger.error("Telegram rejected HTML markup, sending as plain text: %s", text)
                payload = {**payload, "text": plain_text(text)}
                del payload["parse_mode"]
                response = await client.post(api_url, json=payload)
            response.raise_for_status()
        return True
    except Exception as e:
        logger.warning("Telegram message to %s failed: %s", chat_id, e)
        return False


async def send_document(chat_id: str, caption: str, filename: str, content: bytes) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN or not chat_id:
        return False
    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendDocument"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                api_url,
                data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
                files={"document": (filename, content, "text/html")},
            )
            response.raise_for_status()
        return True
    except Exception as e:
        logger.warning("Telegram document to %s failed: %s", chat_id, e)
        return False


async def send_photo(chat_id: str, caption: str, filename: str, content: bytes) -> bool:
    if not settings.TELEGRAM_BOT_TOKEN or not chat_id:
        return False
    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendPhoto"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                api_url,
                data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
                files={"photo": (filename, content, "image/png")},
            )
            response.raise_for_status()
        return True
    except Exception as e:
        logger.warning("Telegram photo to %s failed: %s", chat_id, e)
        return False


async def send_channel(text: str) -> bool:
    return await send_to_chat(settings.TELEGRAM_CHAT_ID, text)


async def send_channel_photo(caption: str, content: bytes) -> bool:
    return await send_photo(settings.TELEGRAM_CHAT_ID, caption, "pricepulse.png", content)


async def _recipients(include_staff: bool) -> set:
    chat_ids = {str(uid) for uid in settings.telegram_admin_ids_list}
    try:
        async with UnitOfWork() as uow:
            chat_ids.update(await uow.users.admin_telegram_ids(include_staff))
    except Exception as e:
        logger.warning("Failed to load admin telegram ids: %s", e)
    return chat_ids


async def send_admins(text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    for cid in await _recipients(include_staff=True):
        await send_to_chat(cid, text)


async def send_admins_document(caption: str, filename: str, content: bytes) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    for cid in await _recipients(include_staff=True):
        if not await send_document(cid, caption, filename, content):
            await send_to_chat(cid, caption)


async def send_superusers(text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    for cid in await _recipients(include_staff=False):
        await send_to_chat(cid, text)


def _item(link: LinkContext) -> str:
    return f"<b>{escape(link.partner_name)}</b> · {escape(link.item_name)}"


def format_price_changed(e: PriceChanged) -> str:
    return (
        f"{price_arrow(e.old_price, e.new_price)} {_item(e.link)} · "
        f"{money(e.old_price)}→{money(e.new_price)} ₴{rrp_tail(e.new_price, e.link.rrp)}"
    )


def format_availability_changed(e: AvailabilityChanged) -> str:
    return f"📦 {_item(e.link)} · {availability_text(e.new_available)}"


def format_rrp_crossed(e: RrpCrossed) -> str:
    emoji, delta = rrp_status(e.price, e.link.rrp) or ("🟢", "=РРЦ")
    suffix = "" if delta == "=РРЦ" else " РРЦ"
    return f"{emoji} {_item(e.link)} · {money(e.price)} ₴ {delta}{suffix}"


def format_price_rejected(e: PriceRejected) -> str:
    who = subject(e.title, e.url)
    if e.invalid:
        return f"❗ {who}: некоректна ціна {money(e.new_price)} ₴, не збережено"
    old = f"{money(e.old_price)}→" if e.old_price is not None else ""
    return f"🟠 {who}: підозріла ціна {old}{money(e.new_price)} ₴, чекаю повтору"


def format_link_failing(e: LinkFailing) -> str:
    reason = escape(e.reason.split(" (")[0][:80])
    return f"🔴 {subject(e.title, e.url)}: не оновлюється ×{e.failures}, {reason}"


def format_link_recovered(e: LinkRecovered) -> str:
    return f"✅ {subject(e.title, e.url)}: знову оновлюється"


def format_link_disabled(e: LinkDisabled) -> str:
    return f"🗑 {subject(e.title, e.url)}: вимкнено, сторінки немає"


def format_shop_parser_broken(e: ShopParserBroken) -> str:
    sample = " · зразок у файлі" if e.page else ""
    return f"🛠 Парсер {escape(e.shop)}: не розпізнано {e.failing}/{e.total}{sample}"


def format_shop_parser_recovered(e: ShopParserRecovered) -> str:
    return f"✅ Парсер {escape(e.shop)} знову працює"


def sample_filename(e: ShopParserBroken) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", e.slug).strip("-") or "shop"
    return f"{slug}-{datetime.now(UTC):%Y%m%d-%H%M}.html"


async def send_shop_parser_broken(e: ShopParserBroken) -> None:
    text = format_shop_parser_broken(e)
    if e.page:
        await send_admins_document(text, sample_filename(e), e.page)
    else:
        await send_admins(text)


def format_user_registered(e: UserRegistered) -> str:
    details = " · ".join(escape(v) for v in (e.email, e.name, e.phone) if v)
    return f"👤 Новий користувач: {details}. Підтвердіть в адмінці"


CHANNEL_DIGEST = ChannelDigest()


def _digest_enabled() -> bool:
    return (
        settings.TELEGRAM_DIGEST_MINUTES > 0
        and bool(settings.TELEGRAM_BOT_TOKEN)
        and bool(settings.TELEGRAM_CHAT_ID)
    )


async def send_channel_change(formatter, event) -> None:
    if _digest_enabled() and CHANNEL_DIGEST.add(event):
        return
    await send_channel(formatter(event))


async def flush_channel_digest() -> int:
    return await CHANNEL_DIGEST.flush(send_channel)


# (event type, formatter, audience). Senders are looked up at call time so tests can patch them.
_ROUTES = [
    (PriceChanged, format_price_changed, "channel"),
    (AvailabilityChanged, format_availability_changed, "channel"),
    (RrpCrossed, format_rrp_crossed, "channel"),
    (PriceRejected, format_price_rejected, "admins"),
    (LinkFailing, format_link_failing, "admins"),
    (LinkRecovered, format_link_recovered, "admins"),
    (LinkDisabled, format_link_disabled, "admins"),
    (ShopParserRecovered, format_shop_parser_recovered, "admins"),
    (UserRegistered, format_user_registered, "superusers"),
]

_SENDERS = {
    "admins": lambda text: send_admins(text),
    "superusers": lambda text: send_superusers(text),
}


def _handler(formatter, audience: str):
    async def handle(event) -> None:
        if audience == "channel":
            await send_channel_change(formatter, event)
        else:
            await _SENDERS[audience](formatter(event))

    handle.__name__ = f"telegram_{formatter.__name__}"
    return handle


def register(bus) -> None:
    for event_type, formatter, audience in _ROUTES:
        bus.subscribe(event_type, _handler(formatter, audience))
    bus.subscribe(ShopParserBroken, lambda e: send_shop_parser_broken(e))
