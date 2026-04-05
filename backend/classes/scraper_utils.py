import re
from typing import Optional

from app.services.scraping.scraper_utils import check_availability


def clean_price(price_str: str) -> Optional[int]:
    if not price_str:
        return None
    cleaned = re.sub(r'[^\d]', '', str(price_str))
    return int(cleaned) if cleaned else None


def get_article_from_title(title: str) -> Optional[str]:
    if not title:
        return None
    patterns = [
        r'([A-Z]{2,}[-\s]?\d+[A-Z0-9]*)',
        r'(\d{4,}[A-Z]*)',
        r'([A-Z]+\d+[A-Z0-9-]*)',
    ]
    for pattern in patterns:
        match = re.search(pattern, title.upper())
        if match:
            return match.group(1).replace(' ', '-')
    return None


def custom_article_extractor(title: str, pattern: str = None) -> Optional[str]:
    if not title:
        return None
    if pattern:
        match = re.search(pattern, title)
        return match.group(1) if match else None
    return get_article_from_title(title)
