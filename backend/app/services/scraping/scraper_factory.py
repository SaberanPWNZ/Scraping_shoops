"""Scraper factory"""
from typing import Optional
import logging
from app.services.scraping.base_scraper import BaseScraper
from app.services.scraping.partner_detector import PartnerDetector

logger = logging.getLogger(__name__)


class ScraperFactory:
    """
    Factory for creating store scrapers
    Implements Factory pattern for scraper instantiation
    """
    
    _scrapers = {}
    
    @classmethod
    def register_scraper(cls, partner_name: str, scraper_class: type):
        """
        Register a scraper class for a partner
        
        Args:
            partner_name: Partner identifier
            scraper_class: Scraper class (must inherit from BaseScraper)
        """
        if not issubclass(scraper_class, BaseScraper):
            raise ValueError(f"Scraper class must inherit from BaseScraper")
        
        cls._scrapers[partner_name.lower()] = scraper_class
        logger.info(f"Registered scraper for {partner_name}")
    
    @classmethod
    def create_scraper(cls, partner_name: str) -> Optional[BaseScraper]:
        """
        Create a scraper instance for a partner
        
        Args:
            partner_name: Partner identifier
        
        Returns:
            Scraper instance or None if not found
        """
        partner_name = partner_name.lower()
        
        if partner_name not in cls._scrapers:
            logger.warning(f"No scraper registered for {partner_name}")
            return None
        
        scraper_class = cls._scrapers[partner_name]
        return scraper_class()
    
    @classmethod
    def create_scraper_from_url(cls, url: str) -> Optional[BaseScraper]:
        """
        Create a scraper instance by detecting partner from URL
        
        Args:
            url: Product URL
        
        Returns:
            Scraper instance or None if partner not detected/supported
        """
        partner_name = PartnerDetector.detect_partner(url)
        if partner_name == 'unknown':
            logger.warning(f"Could not detect partner from URL: {url}")
            return None
        
        return cls.create_scraper(partner_name)
    
    @classmethod
    def get_available_scrapers(cls) -> list:
        """Get list of available scraper names"""
        return list(cls._scrapers.keys())
    
    @classmethod
    def is_scraper_available(cls, partner_name: str) -> bool:
        """Check if scraper is available for partner"""
        return partner_name.lower() in cls._scrapers
