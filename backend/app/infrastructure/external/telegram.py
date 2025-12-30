"""Telegram notification service"""
from typing import Optional, List
import logging
from aiogram import Bot
from app.core.config import settings

logger = logging.getLogger(__name__)


class TelegramService:
    """Service for sending Telegram notifications"""
    
    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.admin_ids = settings.TELEGRAM_ADMIN_IDS
        self.bot: Optional[Bot] = None
        
        if self.bot_token:
            self.bot = Bot(token=self.bot_token)
    
    async def send_message(self, chat_id: int, message: str, parse_mode: str = "HTML") -> bool:
        """
        Send message to a specific chat
        
        Args:
            chat_id: Telegram chat ID
            message: Message text
            parse_mode: Parse mode (HTML or Markdown)
        
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.bot:
            logger.warning("Telegram bot not configured")
            return False
        
        try:
            await self.bot.send_message(chat_id=chat_id, text=message, parse_mode=parse_mode)
            logger.info(f"Message sent to {chat_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to send message to {chat_id}: {e}")
            return False
    
    async def send_to_admins(self, message: str) -> int:
        """
        Send message to all admin users
        
        Args:
            message: Message text
        
        Returns:
            Number of admins who received the message
        """
        if not self.admin_ids:
            logger.warning("No admin IDs configured")
            return 0
        
        success_count = 0
        for admin_id in self.admin_ids:
            if await self.send_message(admin_id, message):
                success_count += 1
        
        return success_count
    
    async def notify_scraping_complete(
        self,
        partner_name: str,
        items_count: int,
        duration: float
    ) -> bool:
        """
        Notify admins about completed scraping task
        
        Args:
            partner_name: Name of the partner
            items_count: Number of items scraped
            duration: Duration in seconds
        
        Returns:
            True if notification sent successfully
        """
        message = (
            f"🎉 <b>Scraping Complete</b>\n"
            f"Partner: {partner_name}\n"
            f"Items found: {items_count}\n"
            f"Duration: {duration:.2f}s"
        )
        
        success_count = await self.send_to_admins(message)
        return success_count > 0
    
    async def notify_scraping_error(
        self,
        partner_name: str,
        error_message: str
    ) -> bool:
        """
        Notify admins about scraping error
        
        Args:
            partner_name: Name of the partner
            error_message: Error message
        
        Returns:
            True if notification sent successfully
        """
        message = (
            f"❌ <b>Scraping Error</b>\n"
            f"Partner: {partner_name}\n"
            f"Error: {error_message}"
        )
        
        success_count = await self.send_to_admins(message)
        return success_count > 0
    
    async def close(self):
        """Close bot session"""
        if self.bot:
            await self.bot.session.close()


class TelegramNotifier:
    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.admin_ids = settings.TELEGRAM_ADMIN_IDS
    
    def send_message(self, message: str) -> bool:
        if not self.bot_token or not self.admin_ids:
            logger.warning("Telegram not configured")
            return False
        
        import requests
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        
        for admin_id in self.admin_ids:
            try:
                response = requests.post(url, json={
                    "chat_id": admin_id,
                    "text": message,
                    "parse_mode": "HTML"
                }, timeout=10)
                response.raise_for_status()
            except Exception as e:
                logger.error(f"Failed to send message to {admin_id}: {e}")
                return False
        return True


telegram_service = TelegramService()
