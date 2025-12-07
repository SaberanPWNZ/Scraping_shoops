"""
Common scraper utilities and constants
Reduces code duplication across store scrapers
"""
import logging
from typing import Dict, Optional
from django.utils import timezone

logger = logging.getLogger(__name__)


class ScraperConstants:
    """Common constants for all scrapers"""
    DEFAULT_CURRENCY = "UAH"
    AVAILABILITY_STRINGS_UA = ['в наявності', 'доступно', 'є', 'є в наявності']
    AVAILABILITY_STRINGS_RU = ['есть', 'доступно', 'в наличии']
    ALL_AVAILABILITY_STRINGS = AVAILABILITY_STRINGS_UA + AVAILABILITY_STRINGS_RU
    
    # Status for empty parse results
    EMPTY_PARSE_WARNING = "Не вдалось спарсити данні - 0 товарів"
    SUCCESS_MESSAGE_TEMPLATE = "Збережено/Оновлено {} товарів для партнера {} (бренд {})"


def normalize_price(price_str: str) -> Optional[float]:
    """
    Normalize price string to float
    
    Args:
        price_str: Price as string (e.g., '89.99', '89,99', '89.99 ₴')
    
    Returns:
        Price as float or None if invalid
    """
    if not price_str or price_str == "N/A":
        return None
    
    try:
        # Remove common currency symbols and whitespace
        cleaned = price_str.replace('₴', '').replace('$', '').strip()
        # Replace comma with dot for decimal
        cleaned = cleaned.replace(',', '.')
        # Remove any non-numeric characters except dot
        cleaned = ''.join(c for c in cleaned if c.isdigit() or c == '.')
        return float(cleaned) if cleaned else None
    except (ValueError, AttributeError):
        logger.warning("Failed to normalize price: %s", price_str)
        return None


def check_availability(status_str: Optional[str]) -> bool:
    """
    Check if item is available based on status string
    
    Args:
        status_str: Status string from scraper
    
    Returns:
        True if available, False otherwise
    """
    if not status_str:
        return False
    
    status_lower = status_str.lower().strip()
    return any(avail in status_lower for avail in ScraperConstants.ALL_AVAILABILITY_STRINGS)


def log_scraper_result(partner_name: str, brand: str, items_count: int, 
                       success: bool = True):
    """
    Log scraper execution result
    
    Args:
        partner_name: Name of partner
        brand: Brand scraped (WACOM, XP-Pen, etc.)
        items_count: Number of items found/saved
        success: Whether scraping was successful
    """
    if success:
        message = ScraperConstants.SUCCESS_MESSAGE_TEMPLATE.format(
            items_count, partner_name, brand
        )
        logger.info(message)
    else:
        logger.warning(
            "Не вдалось спарсити данні %s/%s - %d товарів",
            partner_name,
            brand,
            items_count
        )


def validate_scraped_item(item: Dict) -> bool:
    """
    Validate scraped item has required fields
    
    Args:
        item: Scraped item dictionary
    
    Returns:
        True if valid, False otherwise
    """
    required_fields = ['article', 'price']
    
    for field in required_fields:
        if not item.get(field):
            return False
    
    return True


class ScrapeStatistics:
    """Track scraping statistics"""
    
    def __init__(self):
        self.total_items = 0
        self.saved_items = 0
        self.skipped_items = 0
        self.errors = []
        self.start_time = timezone.now()
    
    def add_success(self):
        """Record successful item save"""
        self.saved_items += 1
        self.total_items += 1
    
    def add_skip(self, reason: str = ""):
        """Record skipped item"""
        self.skipped_items += 1
        self.total_items += 1
        if reason:
            self.errors.append(reason)
    
    def add_error(self, error: str):
        """Record error"""
        self.errors.append(error)
    
    def get_summary(self) -> Dict:
        """Get summary statistics"""
        duration = (timezone.now() - self.start_time).total_seconds()
        return {
            'total_items': self.total_items,
            'saved_items': self.saved_items,
            'skipped_items': self.skipped_items,
            'error_count': len(self.errors),
            'duration_seconds': round(duration, 2),
            'items_per_second': round(self.total_items / duration, 2) if duration > 0 else 0
        }
    
    def __str__(self) -> str:
        summary = self.get_summary()
        return (
            f"Scraping Statistics:\n"
            f"  Total: {summary['total_items']}\n"
            f"  Saved: {summary['saved_items']}\n"
            f"  Skipped: {summary['skipped_items']}\n"
            f"  Duration: {summary['duration_seconds']}s\n"
            f"  Speed: {summary['items_per_second']} items/sec"
        )
