"""Base scraper abstract class"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import httpx
from bs4 import BeautifulSoup
import logging
from app.services.scraping.scraper_utils import (
    clean_price,
    get_article_from_title,
    check_availability,
    ScrapeStatistics
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """
    Abstract base class for all store scrapers
    Implements SOLID principles:
    - Single Responsibility: Each scraper handles one store
    - Open/Closed: Extend by creating new scrapers, not modifying base
    - Liskov Substitution: All scrapers can be used interchangeably
    - Interface Segregation: Only essential methods in base
    - Dependency Inversion: Depend on abstraction (BaseScraper)
    """
    
    def __init__(self, base_url: str, headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url
        self.headers = headers or self._get_default_headers()
        self.stats = ScrapeStatistics()
        self.timeout = settings.SCRAPING_TIMEOUT
        self.max_retries = settings.SCRAPING_MAX_RETRIES
    
    def _get_default_headers(self) -> Dict[str, str]:
        """Get default HTTP headers"""
        return {
            'User-Agent': settings.SCRAPING_USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'uk-UA,uk;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
    
    async def fetch_page(self, url: str) -> Optional[str]:
        """
        Fetch page content with retries
        
        Args:
            url: URL to fetch
        
        Returns:
            Page HTML content or None if failed
        """
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(url, headers=self.headers)
                    response.raise_for_status()
                    return response.text
            except httpx.HTTPError as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt == self.max_retries - 1:
                    logger.error(f"Failed to fetch {url} after {self.max_retries} attempts")
                    return None
        return None
    
    def parse_html(self, html: str) -> BeautifulSoup:
        """
        Parse HTML content with BeautifulSoup
        
        Args:
            html: HTML content string
        
        Returns:
            BeautifulSoup object
        """
        return BeautifulSoup(html, 'lxml')
    
    @abstractmethod
    async def scrape_products(self, **kwargs) -> List[Dict[str, Any]]:
        """
        Scrape products from store
        Must be implemented by each store scraper
        
        Returns:
            List of product dictionaries with structure:
            {
                'article': str,
                'name': str,
                'price': float,
                'rrp_price': float (optional),
                'status': str,
                'availability': bool,
                'url': str,
                'image_url': str (optional),
                'description': str (optional),
            }
        """
        pass
    
    @abstractmethod
    def get_store_name(self) -> str:
        """Return store name identifier"""
        pass
    
    def extract_price(self, element, selector: str, attribute: Optional[str] = None) -> Optional[float]:
        """
        Extract and clean price from element
        
        Args:
            element: BeautifulSoup element
            selector: CSS selector or class name
            attribute: Optional attribute name to extract from
        
        Returns:
            Cleaned price as float or None
        """
        try:
            price_elem = element.find(class_=selector) if not attribute else element.select_one(selector)
            if not price_elem:
                return None
            
            price_text = price_elem.get(attribute) if attribute else price_elem.get_text()
            return clean_price(price_text)
        except Exception as e:
            logger.debug(f"Failed to extract price: {e}")
            return None
    
    def extract_text(self, element, selector: str) -> Optional[str]:
        """
        Extract text from element
        
        Args:
            element: BeautifulSoup element
            selector: CSS selector or class name
        
        Returns:
            Cleaned text or None
        """
        try:
            text_elem = element.find(class_=selector)
            if not text_elem:
                return None
            return text_elem.get_text(strip=True)
        except Exception as e:
            logger.debug(f"Failed to extract text: {e}")
            return None
    
    async def scrape_and_validate(self, **kwargs) -> List[Dict[str, Any]]:
        """
        Scrape products and validate results
        
        Returns:
            List of validated product dictionaries
        """
        try:
            products = await self.scrape_products(**kwargs)
            
            # Validate and filter products
            validated_products = []
            for product in products:
                if self._validate_product(product):
                    validated_products.append(product)
                    self.stats.add_success()
                else:
                    self.stats.add_skip("Invalid product data")
            
            logger.info(f"{self.get_store_name()}: {self.stats}")
            return validated_products
        
        except Exception as e:
            logger.error(f"Error scraping {self.get_store_name()}: {e}")
            self.stats.add_error(str(e))
            return []
    
    def _validate_product(self, product: Dict[str, Any]) -> bool:
        """Validate product has required fields"""
        required_fields = ['article', 'name', 'price']
        for field in required_fields:
            if not product.get(field):
                return False
        return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get scraping statistics"""
        return self.stats.get_summary()
