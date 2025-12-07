"""
Partner detection service for identifying which partner a URL belongs to.
Matches URLs against known partner patterns and extracts relevant data.
"""
import re
from urllib.parse import urlparse
from typing import Optional, Tuple, Dict, Any


class BasePartnerExtractor:
    """Base class for partner-specific URL extractors"""
    
    partner_name: str = ""
    url_patterns: list = []
    
    @classmethod
    def can_handle(cls, url: str) -> bool:
        """Check if this extractor can handle the URL"""
        for pattern in cls.url_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        return False
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        """Extract product ID from URL"""
        raise NotImplementedError
    
    @classmethod
    def get_name(cls) -> str:
        """Get partner display name"""
        return cls.partner_name


class RozetkaExtractor(BasePartnerExtractor):
    """Rozetka.ua partner extractor"""
    partner_name = "rozetka"
    url_patterns = [
        r'rozetka\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        # Format: https://rozetka.ua/p/id/
        match = re.search(r'/p/(\d+)/', url)
        return match.group(1) if match else None


class ComfyExtractor(BasePartnerExtractor):
    """Comfy.ua partner extractor"""
    partner_name = "comfy"
    url_patterns = [
        r'comfy\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        # Format: https://comfy.ua/uk/products/id/
        match = re.search(r'/products/(\d+)/', url)
        return match.group(1) if match else None


class MoyoExtractor(BasePartnerExtractor):
    """MOYO.ua partner extractor"""
    partner_name = "moyo"
    url_patterns = [
        r'moyo\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d{5,})', url)
        return match.group(1) if match else None


class FotosExtractor(BasePartnerExtractor):
    """Fotos.ua partner extractor"""
    partner_name = "fotos"
    url_patterns = [
        r'fotos\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\w+)/', url)
        return match.group(1) if match else None


class FExtractor(BasePartnerExtractor):
    """F.ua partner extractor"""
    partner_name = "f"
    url_patterns = [
        r'f\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d+)\.html', url)
        return match.group(1) if match else None


class MTAExtractor(BasePartnerExtractor):
    """MTA.ua partner extractor"""
    partner_name = "mta"
    url_patterns = [
        r'mta\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/item/(\d+)', url)
        return match.group(1) if match else None


class AuchanExtractor(BasePartnerExtractor):
    """Auchan.ua partner extractor"""
    partner_name = "auchan"
    url_patterns = [
        r'auchan\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/p/(\d+)/', url)
        return match.group(1) if match else None


class CitrusExtractor(BasePartnerExtractor):
    """Citrus.ua partner extractor"""
    partner_name = "citrus"
    url_patterns = [
        r'citrus\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)/', url)
        return match.group(1) if match else None


class ClickExtractor(BasePartnerExtractor):
    """Click.ua partner extractor"""
    partner_name = "click"
    url_patterns = [
        r'click\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class BrainExtractor(BasePartnerExtractor):
    """Brain.com.ua partner extractor"""
    partner_name = "brain"
    url_patterns = [
        r'brain\.com\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/p/(\d+)/', url)
        return match.group(1) if match else None


class ComtradingExtractor(BasePartnerExtractor):
    """Comtrading.ua partner extractor"""
    partner_name = "comtrading"
    url_patterns = [
        r'comtrading\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/item/(\d+)', url)
        return match.group(1) if match else None


class EXEExtractor(BasePartnerExtractor):
    """EXE.ua partner extractor"""
    partner_name = "exe"
    url_patterns = [
        r'exe\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class ItboxExtractor(BasePartnerExtractor):
    """Itbox.ua partner extractor"""
    partner_name = "itbox"
    url_patterns = [
        r'itbox\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/p/(\d+)', url)
        return match.group(1) if match else None


class KTCExtractor(BasePartnerExtractor):
    """KTC.ua partner extractor"""
    partner_name = "ktc"
    url_patterns = [
        r'ktc\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d+)', url)
        return match.group(1) if match else None


class PortativExtractor(BasePartnerExtractor):
    """Portativ.ua partner extractor"""
    partner_name = "portativ"
    url_patterns = [
        r'portativ\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class TelemartExtractor(BasePartnerExtractor):
    """Telemart.ua partner extractor"""
    partner_name = "telemart"
    url_patterns = [
        r'telemart\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d+)\.html', url)
        return match.group(1) if match else None


class WacomStoreExtractor(BasePartnerExtractor):
    """WacomStore.ua partner extractor"""
    partner_name = "wacomstore"
    url_patterns = [
        r'wacom[\w\-]*\.ua',
        r'wacomstore',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class WOExtractor(BasePartnerExtractor):
    """WO.ua partner extractor"""
    partner_name = "wo"
    url_patterns = [
        r'wo\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d+)', url)
        return match.group(1) if match else None


class CANExtractor(BasePartnerExtractor):
    """CAN.ua partner extractor"""
    partner_name = "can"
    url_patterns = [
        r'can\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class SetevuhaExtractor(BasePartnerExtractor):
    """Setevuha.ua partner extractor"""
    partner_name = "setevuha"
    url_patterns = [
        r'setevuha\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/(\d+)', url)
        return match.group(1) if match else None


class FoxrotExtractor(BasePartnerExtractor):
    """Foxtrot.ua partner extractor"""
    partner_name = "foxtrot"
    url_patterns = [
        r'foxtrot\.ua',
    ]
    
    @classmethod
    def extract_product_id(cls, url: str) -> Optional[str]:
        match = re.search(r'/product/(\d+)', url)
        return match.group(1) if match else None


class PartnerDetector:
    """Main service for detecting partner from URL"""
    
    # List of all available extractors
    EXTRACTORS = [
        RozetkaExtractor,
        ComfyExtractor,
        MoyoExtractor,
        FotosExtractor,
        FExtractor,
        MTAExtractor,
        AuchanExtractor,
        CitrusExtractor,
        ClickExtractor,
        BrainExtractor,
        ComtradingExtractor,
        EXEExtractor,
        ItboxExtractor,
        KTCExtractor,
        PortativExtractor,
        TelemartExtractor,
        WacomStoreExtractor,
        WOExtractor,
        CANExtractor,
        SetevuhaExtractor,
        FoxrotExtractor,
    ]
    
    @classmethod
    def detect_partner(cls, url: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Detect partner from URL and extract product ID.
        
        Args:
            url: The URL to analyze
            
        Returns:
            Tuple of (partner_name, product_id) or (None, None) if no partner found
        """
        if not url:
            return None, None
        
        for extractor in cls.EXTRACTORS:
            if extractor.can_handle(url):
                product_id = extractor.extract_product_id(url)
                return extractor.get_name(), product_id
        
        return None, None
    
    @classmethod
    def get_all_partners(cls) -> Dict[str, str]:
        """Get dictionary of all available partners"""
        return {
            extractor.get_name(): extractor.partner_name
            for extractor in cls.EXTRACTORS
        }
    
    @classmethod
    def is_valid_partner_url(cls, url: str) -> bool:
        """Check if URL belongs to a known partner"""
        partner, _ = cls.detect_partner(url)
        return partner is not None


if __name__ == "__main__":
    # Test the detector
    test_urls = [
        "https://rozetka.ua/p/123456/",
        "https://comfy.ua/uk/products/987654/",
        "https://moyo.ua/12345/",
        "https://unknown-site.com/product/123",
    ]
    
    for url in test_urls:
        partner, product_id = PartnerDetector.detect_partner(url)
        print(f"URL: {url}")
        print(f"  Partner: {partner}, Product ID: {product_id}\n")
