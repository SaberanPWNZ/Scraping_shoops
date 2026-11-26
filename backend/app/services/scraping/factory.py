from app.core.config import settings
from app.services.scraping.product_scraper import ProductScraper


def default_scraper() -> ProductScraper:
    return ProductScraper(
        timeout=settings.SCRAPING_TIMEOUT, max_retries=settings.SCRAPING_MAX_RETRIES
    )
