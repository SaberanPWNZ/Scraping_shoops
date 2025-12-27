"""Telegram notification service wrapper"""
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
        user_telegram_id: Optional[int] = None
    ):
        """Notify about price change"""
        change_emoji = "📉" if new_price < old_price else "📈"
        change_pct = ((new_price - old_price) / old_price) * 100
        
        message = (
            f"{change_emoji} <b>Price Change Alert</b>\n\n"
            f"Item: {item_name}\n"
            f"Partner: {partner_name}\n"
            f"Old price: {old_price:.2f} UAH\n"
            f"New price: {new_price:.2f} UAH\n"
            f"Change: {change_pct:+.1f}%"
        )
        
        if user_telegram_id:
            await self.telegram.send_message(user_telegram_id, message)
        else:
            await self.telegram.send_to_admins(message)
    
    async def notify_new_item(
        self,
        item_name: str,
        partner_name: str,
        price: float
    ):
        """Notify about new item found"""
        message = (
            f"🆕 <b>New Item Found</b>\n\n"
            f"Item: {item_name}\n"
            f"Partner: {partner_name}\n"
            f"Price: {price:.2f} UAH"
        )
        
        await self.telegram.send_to_admins(message)
    
    async def notify_item_out_of_stock(
        self,
        item_name: str,
        partner_name: str
    ):
        """Notify about item out of stock"""
        message = (
            f"⚠️ <b>Out of Stock</b>\n\n"
            f"Item: {item_name}\n"
            f"Partner: {partner_name}"
        )
        
        await self.telegram.send_to_admins(message)


from typing import Optional
