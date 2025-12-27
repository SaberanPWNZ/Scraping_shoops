"""Product matcher service"""
from typing import List, Dict, Any, Optional, Tuple
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)


class ProductMatcher:
    """
    Service for matching scraped products with catalog items
    Uses fuzzy matching and multiple criteria
    """
    
    # Confidence thresholds
    HIGH_CONFIDENCE_THRESHOLD = 0.90
    MEDIUM_CONFIDENCE_THRESHOLD = 0.70
    LOW_CONFIDENCE_THRESHOLD = 0.50
    
    @staticmethod
    def calculate_text_similarity(text1: str, text2: str) -> float:
        """
        Calculate similarity between two text strings
        
        Args:
            text1: First text
            text2: Second text
        
        Returns:
            Similarity score (0.0 to 1.0)
        """
        if not text1 or not text2:
            return 0.0
        
        # Normalize texts
        text1 = text1.lower().strip()
        text2 = text2.lower().strip()
        
        return SequenceMatcher(None, text1, text2).ratio()
    
    @classmethod
    def match_by_article(cls, scraped_article: str, catalog_article: str) -> Tuple[bool, float]:
        """
        Match products by article code
        
        Returns:
            (is_match, confidence_score)
        """
        if not scraped_article or not catalog_article:
            return False, 0.0
        
        # Exact match
        if scraped_article.upper() == catalog_article.upper():
            return True, 1.0
        
        # Fuzzy match
        similarity = cls.calculate_text_similarity(scraped_article, catalog_article)
        if similarity >= 0.85:
            return True, similarity
        
        return False, similarity
    
    @classmethod
    def match_by_ean(cls, scraped_ean: str, catalog_ean: str) -> Tuple[bool, float]:
        """
        Match products by EAN code
        
        Returns:
            (is_match, confidence_score)
        """
        if not scraped_ean or not catalog_ean:
            return False, 0.0
        
        # EAN should be exact match
        if scraped_ean == catalog_ean:
            return True, 1.0
        
        return False, 0.0
    
    @classmethod
    def match_by_name(cls, scraped_name: str, catalog_name: str) -> Tuple[bool, float]:
        """
        Match products by name
        
        Returns:
            (is_match, confidence_score)
        """
        if not scraped_name or not catalog_name:
            return False, 0.0
        
        similarity = cls.calculate_text_similarity(scraped_name, catalog_name)
        
        if similarity >= cls.HIGH_CONFIDENCE_THRESHOLD:
            return True, similarity
        elif similarity >= cls.MEDIUM_CONFIDENCE_THRESHOLD:
            return True, similarity
        
        return False, similarity
    
    @classmethod
    def match_product(
        cls,
        scraped_product: Dict[str, Any],
        catalog_item: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Match scraped product with catalog item
        
        Args:
            scraped_product: Scraped product data
            catalog_item: Catalog item data
        
        Returns:
            Match result with confidence level and reasons
        """
        match_reasons = []
        total_score = 0.0
        weights = {
            'article': 0.4,
            'ean': 0.3,
            'name': 0.3,
        }
        
        # Match by article
        if scraped_product.get('article') and catalog_item.get('article'):
            is_match, score = cls.match_by_article(
                scraped_product['article'],
                catalog_item['article']
            )
            if is_match:
                match_reasons.append(f"Article match (score: {score:.2f})")
                total_score += score * weights['article']
        
        # Match by EAN
        if scraped_product.get('ean') and catalog_item.get('ean'):
            is_match, score = cls.match_by_ean(
                scraped_product['ean'],
                catalog_item['ean']
            )
            if is_match:
                match_reasons.append(f"EAN match (score: {score:.2f})")
                total_score += score * weights['ean']
        
        # Match by name
        if scraped_product.get('name') and catalog_item.get('name'):
            is_match, score = cls.match_by_name(
                scraped_product['name'],
                catalog_item['name']
            )
            if is_match:
                match_reasons.append(f"Name match (score: {score:.2f})")
                total_score += score * weights['name']
        
        # Determine confidence level
        if total_score >= cls.HIGH_CONFIDENCE_THRESHOLD:
            confidence_level = 'high'
        elif total_score >= cls.MEDIUM_CONFIDENCE_THRESHOLD:
            confidence_level = 'medium'
        elif total_score >= cls.LOW_CONFIDENCE_THRESHOLD:
            confidence_level = 'low'
        else:
            confidence_level = 'none'
        
        return {
            'is_match': confidence_level != 'none',
            'confidence_level': confidence_level,
            'confidence_score': round(total_score, 3),
            'match_reasons': match_reasons,
            'catalog_item_id': catalog_item.get('id'),
            'catalog_item_name': catalog_item.get('name'),
        }
    
    @classmethod
    def find_best_matches(
        cls,
        scraped_product: Dict[str, Any],
        catalog_items: List[Dict[str, Any]],
        max_matches: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find best matches for a scraped product from catalog
        
        Args:
            scraped_product: Scraped product data
            catalog_items: List of catalog items
            max_matches: Maximum number of matches to return
        
        Returns:
            List of match results sorted by confidence
        """
        matches = []
        
        for catalog_item in catalog_items:
            match_result = cls.match_product(scraped_product, catalog_item)
            if match_result['is_match']:
                matches.append(match_result)
        
        # Sort by confidence score
        matches.sort(key=lambda x: x['confidence_score'], reverse=True)
        
        return matches[:max_matches]
