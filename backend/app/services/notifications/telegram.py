"""Telegram delivery and the HTML messages for scraping events.

Every value that comes from a shop page, a user or the database goes through escape():
messages are sent with parse_mode=HTML.
"""

import logging
from decimal import Decimal
from html import escape
from typing import Optional

import httpx

from app.core.config import settings
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.notifications.events import (
    AvailabilityChanged,
    LinkContext,
    LinkDisabled,
    LinkFailing,
    LinkRecovered,
    PriceChanged,
    PriceRejected,
    RrpCrossed,
    TrackedUrlFailed,
    UserRegistered,
)

logger = logging.getLogger(__name__)


async def send_to_chat(chat_id: str, text: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN or not chat_id:
        return
    api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(
                api_url, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
            )
    except Exception as e:
        logger.warning("Telegram DM to %s failed: %s", chat_id, e)


async def send_channel(text: str) -> None:
    await send_to_chat(settings.TELEGRAM_CHAT_ID, text)


async def _recipients(include_staff: bool) -> set:
    chat_ids = {str(uid) for uid in settings.telegram_admin_ids_list}
    try:
        async with UnitOfWork() as uow:
            chat_ids.update(await uow.users.admin_telegram_ids(include_staff))
    except Exception as e:
        logger.warning("Failed to load admin telegram ids: %s", e)
    return chat_ids


async def send_admins(text: str) -> None:
    """Admins from TELEGRAM_ADMIN_IDS plus active staff/superusers with a Telegram id."""
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    for cid in await _recipients(include_staff=True):
        await send_to_chat(cid, text)


async def send_superusers(text: str) -> None:
    """Admins from TELEGRAM_ADMIN_IDS plus active superusers: only they can approve users."""
    if not settings.TELEGRAM_BOT_TOKEN:
        return
    for cid in await _recipients(include_staff=False):
        await send_to_chat(cid, text)


def _header(link: LinkContext) -> str:
    return (
        f"<b>{escape(link.partner_name)}</b> — {escape(link.item_name)} | "
        f"{escape(link.article or '')}"
    )


def _go(url: str) -> str:
    return f'<a href="{escape(url)}">перейти</a>'


def _rrp_line(price: Decimal, rrp: Optional[Decimal]) -> str:
    if not rrp:
        return ""
    if price < rrp:
        return f"\n🔴 Нижче РРЦ ({rrp} ₴)"
    if price > rrp:
        return f"\n🟡 Вище РРЦ ({rrp} ₴)"
    return f"\n🟢 Рівно РРЦ ({rrp} ₴)"


def format_price_changed(e) -> str:
    direction = "📈" if e.new_price > e.old_price else "📉"
    return (
        f"{direction} {_header(e.link)}\n"
        f"{e.old_price} → {e.new_price} ₴{_rrp_line(e.new_price, e.link.rrp)}\n"
        f"{_go(e.link.url)}"
    )


def format_availability_changed(e: AvailabilityChanged) -> str:
    def state(available: bool) -> str:
        return "🟢 є в наявності" if available else "🔴 відсутній"

    return (
        f"📦 {_header(e.link)}\n"
        f"{state(e.old_available)} → {state(e.new_available)}\n"
        f"{_go(e.link.url)}"
    )


def format_rrp_crossed(e: RrpCrossed) -> str:
    rrp = e.link.rrp
    if e.below:
        circle, text = "🔴", f"Нижче РРЦ: {e.price} ₴ (РРЦ: {rrp} ₴)"
    elif e.price == rrp:
        circle, text = "🟢", f"Ціна рівна РРЦ: {e.price} ₴ (РРЦ: {rrp} ₴)"
    else:
        circle, text = "🟡", f"Ціна повернулась вище РРЦ: {e.price} ₴ (РРЦ: {rrp} ₴)"
    return f"{circle} {_header(e.link)}\n{text}\n{_go(e.link.url)}"


def format_price_rejected(e: PriceRejected) -> str:
    if e.invalid:
        return f"❗ <b>Некоректна ціна</b>: {e.new_price} ₴ — не збережено\n{escape(e.url)}"
    return (
        f"🟠 <b>Підозріла ціна</b>: {e.old_price} → {e.new_price} ₴\n"
        f"Збережу, якщо наступний скан покаже те саме\n{escape(e.url)}"
    )


def format_link_failing(e: LinkFailing) -> str:
    return (
        f"🔴 <b>Прив'язка не оновлюється</b> ({e.failures} разів поспіль)\n"
        f"{escape(e.reason)}\n{escape(e.url)}"
    )


def format_link_recovered(e: LinkRecovered) -> str:
    return f"✅ <b>Прив'язка знову оновлюється</b> (після {e.failures} невдач)\n{escape(e.url)}"


def format_link_disabled(e: LinkDisabled) -> str:
    return f"🗑 <b>Прив'язку вимкнено</b>: сторінка не існує{escape(e.detail)}\n{escape(e.url)}"


def format_tracked_url_failed(e: TrackedUrlFailed) -> str:
    return f"⚠️ <b>Не оновлено</b>\nURL: {escape(e.url)}\nСпроби вичерпані"


def format_user_registered(e: UserRegistered) -> str:
    return (
        f"👤 <b>Новий користувач зареєструвався</b>\n\n"
        f"📧 {escape(e.email)}\n"
        f"👤 {escape(e.name or '—')}\n"
        f"📱 {escape(e.phone or '—')}\n\n"
        f"Очікує підтвердження в адмін-панелі."
    )


# (event type, formatter, audience). Senders are looked up at call time so tests can patch them.
_ROUTES = [
    (PriceChanged, format_price_changed, "channel"),
    (AvailabilityChanged, format_availability_changed, "channel"),
    (RrpCrossed, format_rrp_crossed, "channel"),
    (PriceRejected, format_price_rejected, "admins"),
    (LinkFailing, format_link_failing, "admins"),
    (LinkRecovered, format_link_recovered, "admins"),
    (LinkDisabled, format_link_disabled, "admins"),
    (TrackedUrlFailed, format_tracked_url_failed, "admins"),
    (UserRegistered, format_user_registered, "superusers"),
]

_SENDERS = {
    "channel": lambda text: send_channel(text),
    "admins": lambda text: send_admins(text),
    "superusers": lambda text: send_superusers(text),
}


def _handler(formatter, audience: str):
    async def handle(event) -> None:
        await _SENDERS[audience](formatter(event))

    handle.__name__ = f"telegram_{formatter.__name__}"
    return handle


def register(bus) -> None:
    for event_type, formatter, audience in _ROUTES:
        bus.subscribe(event_type, _handler(formatter, audience))
