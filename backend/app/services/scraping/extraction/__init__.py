from collections.abc import Callable

from app.services.scraping.models import ScrapedProduct

Extractor = Callable[[str], ScrapedProduct | None]
