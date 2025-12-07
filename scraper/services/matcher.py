"""
Product matching service for linking scraped products with catalog items.
Uses multiple matching algorithms with confidence scoring.
"""
from typing import Optional, List, Dict, Tuple
from difflib import SequenceMatcher
import re


class ProductMatcher:
    """Service for matching scraped products with catalog items"""
    
    # Matching thresholds
    EXACT_MATCH_THRESHOLD = 0.95  # 95% similarity = high confidence
    STRONG_MATCH_THRESHOLD = 0.80  # 80% similarity = medium confidence
    WEAK_MATCH_THRESHOLD = 0.60   # 60% similarity = low confidence
    
    @staticmethod
    def normalize_string(s: str) -> str:
        """Normalize string for comparison"""
        if not s:
            return ""
        # Convert to lowercase, remove extra whitespace, remove special chars
        s = s.lower().strip()
        s = re.sub(r'[^\w\s\u0400-\u04ff]', '', s)  # Keep Cyrillic
        s = re.sub(r'\s+', ' ', s)
        return s
    
    @staticmethod
    def string_similarity(s1: str, s2: str) -> float:
        """Calculate similarity between two strings (0-1)"""
        s1 = ProductMatcher.normalize_string(s1)
        s2 = ProductMatcher.normalize_string(s2)
        
        if not s1 or not s2:
            return 0.0
        
        matcher = SequenceMatcher(None, s1, s2)
        return matcher.ratio()
    
    @staticmethod
    def match_by_sku(product_data: Dict, catalog_item: Dict) -> Tuple[float, str]:
        """
        Match products by SKU/article number.
        Best match - exact SKU match.
        
        Returns:
            Tuple of (confidence_score, reason)
        """
        scraped_sku = (product_data.get('article') or '').strip()
        catalog_sku = (catalog_item.get('article') or '').strip()
        
        if not scraped_sku or not catalog_sku:
            return 0.0, "SKU missing in one or both products"
        
        if scraped_sku.lower() == catalog_sku.lower():
            return 1.0, f"Exact SKU match: {scraped_sku}"
        
        # Partial SKU match (if scraped SKU is contained in catalog SKU or vice versa)
        if scraped_sku.lower() in catalog_sku.lower() or catalog_sku.lower() in scraped_sku.lower():
            return 0.85, f"Partial SKU match: {scraped_sku} in {catalog_sku}"
        
        return 0.0, "SKU mismatch"
    
    @staticmethod
    def match_by_ean(product_data: Dict, catalog_item: Dict) -> Tuple[float, str]:
        """
        Match products by EAN/barcode.
        Very reliable when both have EAN.
        """
        scraped_ean = (product_data.get('ean') or '').strip()
        catalog_ean = (catalog_item.get('ean') or '').strip()
        
        if not scraped_ean or not catalog_ean:
            return 0.0, "EAN missing in one or both products"
        
        if scraped_ean == catalog_ean:
            return 1.0, f"Exact EAN match: {scraped_ean}"
        
        return 0.0, f"EAN mismatch: {scraped_ean} vs {catalog_ean}"
    
    @staticmethod
    def match_by_title(product_data: Dict, catalog_item: Dict) -> Tuple[float, str]:
        """
        Match products by title similarity.
        Uses string similarity algorithm.
        """
        scraped_title = product_data.get('title', '')
        catalog_title = catalog_item.get('name', '')
        
        if not scraped_title or not catalog_title:
            return 0.0, "Title missing in one or both products"
        
        similarity = ProductMatcher.string_similarity(scraped_title, catalog_title)
        
        if similarity >= 0.95:
            reason = f"Exact title match (95%+)"
        elif similarity >= 0.80:
            reason = f"Strong title match ({similarity:.0%})"
        elif similarity >= 0.60:
            reason = f"Weak title match ({similarity:.0%})"
        else:
            reason = f"Poor title match ({similarity:.0%})"
        
        return similarity, reason
    
    @staticmethod
    def match_by_price(product_data: Dict, catalog_item: Dict) -> Tuple[float, str]:
        """
        Match products by price similarity.
        Price should be close but not exact (within 10-20%).
        """
        try:
            scraped_price = float(product_data.get('price') or 0)
            catalog_price = float(catalog_item.get('rrp_price') or 0)
            
            if not scraped_price or not catalog_price:
                return 0.0, "Price missing in one or both products"
            
            # Calculate price difference percentage
            diff_percent = abs(scraped_price - catalog_price) / catalog_price
            
            if diff_percent <= 0.05:  # Within 5%
                return 0.8, f"Price match within 5%: {scraped_price} vs {catalog_price}"
            elif diff_percent <= 0.15:  # Within 15%
                return 0.5, f"Price close within 15%: {scraped_price} vs {catalog_price}"
            elif diff_percent <= 0.30:  # Within 30%
                return 0.2, f"Price in reasonable range within 30%: {scraped_price} vs {catalog_price}"
            else:
                return 0.0, f"Price too different ({diff_percent:.0%}): {scraped_price} vs {catalog_price}"
        except (ValueError, TypeError):
            return 0.0, "Price comparison failed"
    
    @staticmethod
    def calculate_overall_confidence(
        matches: Dict[str, Tuple[float, str]],
        weights: Optional[Dict[str, float]] = None
    ) -> Tuple[float, List[str], str]:
        """
        Calculate overall confidence score from multiple matching algorithms.
        
        Args:
            matches: Dict of {algorithm_name: (score, reason)}
            weights: Optional weights for each algorithm
            
        Returns:
            Tuple of (confidence_score, match_reasons, confidence_level)
        """
        if not weights:
            # Default weights - prioritize SKU and EAN
            weights = {
                'sku': 0.4,
                'ean': 0.3,
                'title': 0.2,
                'price': 0.1,
            }
        
        weighted_score = 0.0
        total_weight = 0.0
        reasons = []
        
        for algorithm, (score, reason) in matches.items():
            weight = weights.get(algorithm, 0.0)
            if weight > 0:
                weighted_score += score * weight
                total_weight += weight
                if score > 0:
                    reasons.append(reason)
        
        if total_weight == 0:
            confidence_score = 0.0
        else:
            confidence_score = weighted_score / total_weight
        
        # Determine confidence level
        if confidence_score >= ProductMatcher.EXACT_MATCH_THRESHOLD:
            level = 'high'
        elif confidence_score >= ProductMatcher.STRONG_MATCH_THRESHOLD:
            level = 'medium'
        elif confidence_score >= ProductMatcher.WEAK_MATCH_THRESHOLD:
            level = 'low'
        else:
            level = 'low'
        
        return confidence_score, reasons, level
    
    @classmethod
    def match_product(
        cls,
        product_data: Dict,
        catalog_item: Dict,
        weights: Optional[Dict[str, float]] = None
    ) -> Dict:
        """
        Match a scraped product with a catalog item.
        
        Args:
            product_data: Scraped product data {title, article, ean, price, ...}
            catalog_item: Catalog item data {name, article, ean, rrp_price, ...}
            weights: Optional custom weights for algorithms
            
        Returns:
            Dict with {
                'confidence_score': float,
                'confidence_level': 'high'|'medium'|'low',
                'match_reasons': List[str],
                'matched': bool,
            }
        """
        # Run all matching algorithms
        matches = {
            'sku': cls.match_by_sku(product_data, catalog_item),
            'ean': cls.match_by_ean(product_data, catalog_item),
            'title': cls.match_by_title(product_data, catalog_item),
            'price': cls.match_by_price(product_data, catalog_item),
        }
        
        # Calculate overall confidence
        confidence_score, reasons, level = cls.calculate_overall_confidence(matches, weights)
        
        # Product is considered matched if it has at least medium confidence
        matched = confidence_score >= cls.STRONG_MATCH_THRESHOLD
        
        return {
            'confidence_score': round(confidence_score, 3),
            'confidence_level': level,
            'match_reasons': reasons,
            'matched': matched,
            'algorithm_scores': {k: v[0] for k, v in matches.items()},
        }
    
    @classmethod
    def find_best_matches(
        cls,
        product_data: Dict,
        catalog_items: List[Dict],
        top_n: int = 5,
        min_confidence: float = 0.5
    ) -> List[Dict]:
        """
        Find the best matching catalog items for a scraped product.
        
        Args:
            product_data: Scraped product data
            catalog_items: List of catalog items to search
            top_n: Return top N matches
            min_confidence: Minimum confidence threshold
            
        Returns:
            Sorted list of matches with their confidence scores
        """
        results = []
        
        for item in catalog_items:
            match_result = cls.match_product(product_data, item)
            
            if match_result['confidence_score'] >= min_confidence:
                results.append({
                    'item': item,
                    **match_result
                })
        
        # Sort by confidence score descending
        results.sort(key=lambda x: x['confidence_score'], reverse=True)
        
        return results[:top_n]


if __name__ == "__main__":
    # Test the matcher
    scraped_product = {
        'title': 'Wacom One Small Graphics Tablet',
        'article': 'ONE-SMALL',
        'ean': '4548344426625',
        'price': 2500.00,
    }
    
    catalog_items = [
        {
            'name': 'Wacom One Small Graphics Tablet',
            'article': 'ONE-SMALL',
            'ean': '4548344426625',
            'rrp_price': 2490.00,
        },
        {
            'name': 'Wacom Intuos Pro Small',
            'article': 'INTUOS-PRO-S',
            'ean': '4548344426000',
            'rrp_price': 4500.00,
        },
    ]
    
    for item in catalog_items:
        result = ProductMatcher.match_product(scraped_product, item)
        print(f"Item: {item['name']}")
        print(f"  Confidence: {result['confidence_score']} ({result['confidence_level']})")
        print(f"  Reasons: {result['match_reasons']}\n")
