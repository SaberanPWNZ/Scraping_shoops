"""Telegram notification service wrapper"""

from html import escape
from typing import Optional

from app.infrastructure.external.telegram import telegram_service


class TelegramNotificationService:
    """High-level notification service using Telegram"""

    def __init__(self):
        self.telegram = telegram_service

    async def notify_price_change(
        self,
        item_name: str,
        partner_name: str,
        old_price: float,
        new_price: float,
        user_telegram_id: Optional[int] = None,
    ):
        """Notify about price change"""
        change_emoji = "📉" if new_price < old_price else "📈"
        change_pct = ((new_price - old_price) / old_price) * 100

        message = (
            f"{change_emoji} <b>{escape(partner_name)}</b> \u2014 {escape(item_name)}\n"
            f"{old_price:.2f} \u2192 {new_price:.2f} \u20b4 ({change_pct:+.1f}%)"
        )

        if user_telegram_id:
            await self.telegram.send_message(user_telegram_id, message)
        else:
            await self.telegram.send_to_admins(message)

    async def notify_new_item(self, item_name: str, partner_name: str, price: float):
        """Notify about new item found"""
        message = (
            f"\ud83c\udd95 <b>{escape(partner_name)}</b> \u2014 {escape(item_name)}\n"
            f"\u0426\u0456\u043d\u0430: {price:.2f} \u20b4"
        )

        await self.telegram.send_to_admins(message)

    async def notify_item_out_of_stock(self, item_name: str, partner_name: str):
        """Notify about item out of stock"""
        message = (
            f"\u26a0\ufe0f <b>{escape(partner_name)}</b> \u2014 {escape(item_name)}\n"
            f"\u041d\u0435\u043c\u0430\u0454 \u0432 \u043d\u0430\u044f\u0432\u043d\u043e\u0441\u0442\u0456"  # noqa: E501
        )
        await self.telegram.send_to_admins(message)
