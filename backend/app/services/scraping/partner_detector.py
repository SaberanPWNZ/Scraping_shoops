"""Partner detector service"""
import re
from typing import Optional
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)


class PartnerDetector:
    """Detect partner/store from URL"""
    
    # Partner domain mappings
    PARTNER_DOMAINS = {
        'rozetka.com.ua': 'rozetka',
        'comfy.ua': 'comfy',
        'moyo.ua': 'moyo',
        'foxtrot.com.ua': 'foxtrot',
        'exe.ua': 'exe',
        'mta.ua': 'mta',
        'auchan.ua': 'auchan',
        'citrus.ua': 'citrus',
        'brain.com.ua': 'brain',
        'click.ua': 'click',
        'comtrading.ua': 'comtrading',
        'itbox.ua': 'itbox',
        'ktc.ua': 'ktc',
        'portativ.ua': 'portativ',
        'setevuha.ua': 'setevuha',
        'telemart.ua': 'telemart',
        'wacomstore.com.ua': 'wacomstore',
        'wo.com.ua': 'wo',
        'can.ua': 'can',
        'f.ua': 'f',
    }
    
    @classmethod
    def detect_partner(cls, url: str) -> str:
        """
        Detect partner from URL
        
        Args:
            url: Product URL
        
        Returns:
            Partner identifier or 'unknown'
        """
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            # Remove www. prefix if present
            domain = domain.replace('www.', '')
            
            # Check exact match
            if domain in cls.PARTNER_DOMAINS:
                return cls.PARTNER_DOMAINS[domain]
            
            # Check partial match
            for partner_domain, partner_name in cls.PARTNER_DOMAINS.items():
                if partner_domain in domain:
                    return partner_name
            
            logger.warning(f"Unknown partner domain: {domain}")
            return 'unknown'
        
        except Exception as e:
            logger.error(f"Error detecting partner from URL {url}: {e}")
            return 'unknown'
    
    @classmethod
    def get_partner_list(cls) -> list:
        """Get list of all known partners"""
        return list(set(cls.PARTNER_DOMAINS.values()))
    
    @classmethod
    def is_valid_partner(cls, partner_name: str) -> bool:
        """Check if partner name is valid"""
        return partner_name in cls.get_partner_list()
