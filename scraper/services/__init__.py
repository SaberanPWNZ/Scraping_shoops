"""Services for scraping application"""
from .partner_detector import PartnerDetector, BasePartnerExtractor
from .matcher import ProductMatcher

__all__ = ['PartnerDetector', 'BasePartnerExtractor', 'ProductMatcher']
