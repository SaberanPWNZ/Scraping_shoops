"""Rozetka store scraper"""
from typing import List, Dict, Any, Optional
import logging
from app.services.scraping.base_scraper import BaseScraper
from app.services.scraping.scraper_utils import clean_price, check_availability

logger = logging.getLogger(__name__)


class RozetkaScraper(BaseScraper):
    """Rozetka store scraper"""
    
    STORE_NAME = "rozetka"
    BASE_URL = "https://rozetka.com.ua"
    
    def __init__(self):
        super().__init__(
            base_url=self.BASE_URL,
            headers=None  # Use default headers
        )
    
    def get_store_name(self) -> str:
        """Return store name"""
        return self.STORE_NAME
    
    async def scrape_products(
        self,
        url: Optional[str] = None,
        category: str = "grafic-tablets",
        filters: Optional[Dict[str, str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Scrape products from Rozetka
        
        Args:
            url: Custom URL to scrape (overrides category/filters)
            category: Product category
            filters: URL filters (e.g., {'producer': 'wacom', 'seller': 'rozetka_only'})
        
        Returns:
            List of scraped products
        """
        # Construct URL if not provided
        if not url:
            filter_str = ";".join([f"{k}={v}" for k, v in (filters or {}).items()])
            url = f"{self.BASE_URL}/ua/{category}/c83199/{filter_str}/"
        
        logger.info(f"Scraping Rozetka: {url}")
        
        products = []
        
        try:
            # Fetch page
            html = await self.fetch_page(url)
            if not html:
                logger.error("Failed to fetch Rozetka page")
                return products
            
            # Parse HTML
            soup = self.parse_html(html)
            
            # Find all product tiles
            product_tiles = soup.find_all('div', class_='goods-tile')
            logger.info(f"Found {len(product_tiles)} products on Rozetka")
            
            for tile in product_tiles:
                try:
                    product = self._extract_product_from_tile(tile)
                    if product:
                        products.append(product)
                except Exception as e:
                    logger.warning(f"Error extracting product from tile: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"Error scraping Rozetka: {e}")
        
        return products
    
    def _extract_product_from_tile(self, tile) -> Optional[Dict[str, Any]]:
        """Extract product data from a single product tile"""
        try:
            # Extract title
            title_elem = tile.find('a', class_='goods-tile__heading')
            if not title_elem:
                return None
            
            title = title_elem.get_text(strip=True)
            product_url = title_elem.get('href', '')
            
            # Make URL absolute
            if product_url and not product_url.startswith('http'):
                product_url = f"{self.BASE_URL}{product_url}"
            
            # Extract price
            price_elem = tile.find('span', class_='goods-tile__price-value')
            price = None
            if price_elem:
                price = clean_price(price_elem.get_text())
            else:
                # Try old price if new price not found
                price_old_elem = tile.find('span', class_='goods-tile__price--old')
                if price_old_elem:
                    price = clean_price(price_old_elem.get_text())
            
            # Extract availability status
            status_elem = tile.find('div', class_='goods-tile__availability')
            status = "Available"
            is_available = True
            
            if status_elem:
                status_text = status_elem.get_text(strip=True)
                is_available = check_availability(status_text)
                status = status_text
            
            # Extract article from title (Rozetka doesn't show article directly)
            # This would need custom logic based on title format
            article = self._extract_article_from_title(title)
            
            # Extract image
            image_elem = tile.find('img', class_='goods-tile__picture')
            image_url = None
            if image_elem:
                image_url = image_elem.get('src', '')
            
            product = {
                'article': article,
                'name': title,
                'price': price,
                'status': status,
                'availability': is_available,
                'url': product_url,
                'image_url': image_url,
            }
            
            return product
        
        except Exception as e:
            logger.error(f"Error extracting product: {e}")
            return None
    
    def _extract_article_from_title(self, title: str) -> str:
        """
        Extract article code from product title
        Rozetka-specific logic
        """
        # For Rozetka, article codes are usually in format like "CTH-690"
        import re
        
        # Try to find pattern like CTH-690, DTK-1660, etc.
        pattern = r'[A-Z]{2,}-\d{3,}'
        match = re.search(pattern, title.upper())
        if match:
            return match.group(0)
        
        # Fallback: use first word if it looks like an article
        words = title.split()
        if words and len(words[0]) < 20:
            return words[0].upper()
        
        return title[:20].upper()


# Register scraper with factory
from app.services.scraping.scraper_factory import ScraperFactory
ScraperFactory.register_scraper('rozetka', RozetkaScraper)
