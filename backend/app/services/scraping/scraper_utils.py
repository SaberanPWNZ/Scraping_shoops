"""Common scraper utilities"""
import re
import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ScraperConstants:
    """Common constants for all scrapers"""
    DEFAULT_CURRENCY = "UAH"
    AVAILABILITY_STRINGS_UA = ['в наявності', 'доступно', 'є', 'є в наявності']
    AVAILABILITY_STRINGS_RU = ['есть', 'доступно', 'в наличии']
    ALL_AVAILABILITY_STRINGS = AVAILABILITY_STRINGS_UA + AVAILABILITY_STRINGS_RU
    
    EMPTY_PARSE_WARNING = "Не вдалось спарсити данні - 0 товарів"
    SUCCESS_MESSAGE_TEMPLATE = "Збережено/Оновлено {} товарів для партнера {} (бренд {})"


def clean_price(price_str: str) -> Optional[float]:
    """
    Clean and normalize price string to float
    
    Args:
        price_str: Price as string (e.g., '89.99', '89,99', '89.99 ₴')
    
    Returns:
        Price as float or None if invalid
    """
    if not price_str or price_str == "N/A":
        return None
    
    try:
        # Remove common currency symbols and whitespace
        cleaned = str(price_str).replace('₴', '').replace('$', '').replace('грн', '').strip()
        # Replace comma with dot for decimal
        cleaned = cleaned.replace(',', '.')
        # Remove any non-numeric characters except dot
        cleaned = ''.join(c for c in cleaned if c.isdigit() or c == '.')
        # Remove trailing .00
        if cleaned.endswith('.00'):
            cleaned = cleaned[:-3]
        return float(cleaned) if cleaned else None
    except (ValueError, AttributeError) as e:
        logger.warning(f"Failed to normalize price: {price_str}, error: {e}")
        return None


def get_article_from_title(title: str) -> Optional[str]:
    """
    Extract article/SKU from product title
    
    Args:
        title: Product title string
    
    Returns:
        Article code or None
    """
    if not title:
        return None
    
    # Common patterns for article codes
    patterns = [
        r'[A-Z]{2,}\d{4,}',  # e.g., ACK12345
        r'\d{5,}',  # e.g., 12345
        r'[A-Z]+-\d+',  # e.g., CTH-690
    ]
    
    for pattern in patterns:
        match = re.search(pattern, title.upper())
        if match:
            return match.group(0)
    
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


def validate_scraped_item(item: Dict[str, Any]) -> bool:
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
        self.start_time = datetime.now()
    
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
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics"""
        duration = (datetime.now() - self.start_time).total_seconds()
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
