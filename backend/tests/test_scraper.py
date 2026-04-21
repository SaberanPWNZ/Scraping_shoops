import json
from unittest.mock import patch, MagicMock
from app.services.scraping.product_scraper import (
    ProductScraper,
    _clean_price,
    _normalize_availability,
)


def testCleanPriceNone():
    assert _clean_price(None) is None


def testCleanPriceEmpty():
    assert _clean_price("") is None


def testCleanPriceInteger():
    assert _clean_price(2686) == 2686.0


def testCleanPriceSpacesAndCurrency():
    assert _clean_price("2 686 ₴") == 2686.0


def testCleanPriceCommaDecimal():
    assert _clean_price("1 234,56") == 1234.56


def testCleanPriceEuropeanFormat():
    assert _clean_price("1.234,56") == 1234.56


def testCleanPriceDotDecimal():
    assert _clean_price("1234.56") == 1234.56


def testCleanPriceNonNumeric():
    assert _clean_price("abc") is None


def testNormalizeAvailabilityInStock():
    assert _normalize_availability("InStock") == "in_stock"


def testNormalizeAvailabilityLower():
    assert _normalize_availability("in_stock") == "in_stock"


def testNormalizeAvailabilitySchemaOrgHttps():
    assert _normalize_availability("https://schema.org/InStock") == "in_stock"


def testNormalizeAvailabilityOutOfStock():
    assert _normalize_availability("OutOfStock") == "out_of_stock"


def testNormalizeAvailabilityPreorder():
    assert _normalize_availability("PreOrder") == "preorder"


def testNormalizeAvailabilityUnknown():
    assert _normalize_availability("SomeRandomValue") == "unknown"


def testNormalizeAvailabilityEmpty():
    assert _normalize_availability("") == "unknown"


def testFromJsonldExtractsProduct(productJsonldHtml):
    result = ProductScraper()._from_jsonld(productJsonldHtml)
    assert result is not None
    assert result.title == "Test Laptop"
    assert result.price == 25999.0
    assert result.availability == "in_stock"
    assert result.article == "TL-001"
    assert result.ean == "1234567890123"


def testFromJsonldReturnsNoneNoProduct():
    html = (
        '<html><head><script type="application/ld+json">{"@type":"WebPage"}</script></head></html>'
    )
    assert ProductScraper()._from_jsonld(html) is None


def testFromJsonldReturnsNoneMalformedJson():
    html = '<html><head><script type="application/ld+json">{invalid}</script></head></html>'
    assert ProductScraper()._from_jsonld(html) is None


def testFromJsonldGraphStructure():
    json_ld = (
        '{"@context":"https://schema.org","@graph":[{"@type":"Product",'
        '"name":"Graph Product","offers":{"price":"1500",'
        '"availability":"https://schema.org/InStock"}}]}'
    )
    html = f'<html><head><script type="application/ld+json">{json_ld}</script></head></html>'
    result = ProductScraper()._from_jsonld(html)
    assert result is not None and result.price == 1500.0


def testFromJsonldHighPriceBecomesRrp():
    json_ld = (
        '{"@type":"Product","name":"Item",'
        '"offers":{"price":"1000","highPrice":"1500","availability":"InStock"}}'
    )
    html = f'<html><head><script type="application/ld+json">{json_ld}</script></head></html>'
    result = ProductScraper()._from_jsonld(html)
    assert result.price == 1000.0 and result.rrp_price == 1500.0


def testFromCssExtractsProduct(productCssHtml):
    result = ProductScraper()._from_css(productCssHtml)
    assert result is not None
    assert result.title == "Samsung Monitor 27"
    assert result.price == 8999.0
    assert result.availability == "in_stock"


def testFromCssReturnsNoneNoTitle():
    html = '<html><body><span itemprop="price">999</span></body></html>'
    assert ProductScraper()._from_css(html) is None


def testFromMetaExtractsProduct(productMetaHtml):
    result = ProductScraper()._from_meta(productMetaHtml)
    assert result is not None
    assert result.title == "Wireless Mouse"
    assert result.price == 599.0


def testFromMetaReturnsNoneNoTitle():
    html = '<html><head><meta property="product:price:amount" content="100"></head></html>'
    assert ProductScraper()._from_meta(html) is None


def testFromExeCanvasNoData():
    assert ProductScraper()._from_exe_canvas("<html><body>no canvas</body></html>") is None


def testFromExeCanvasExtractsPrice():
    pixel_data = [[[255, 255, 255]] * 10 for _ in range(5)]
    html = f"""<html><body>
    <h1>Test Product</h1>
    <script>const data = {json.dumps(pixel_data)};</script>
    <link itemprop="availability" href="https://schema.org/InStock" />
    </body></html>"""

    mock_img = MagicMock()
    mock_img.load.return_value = {}
    mock_img.resize.return_value = mock_img
    mock_img.save = MagicMock()
    mock_pil_image = MagicMock()
    mock_pil_image.new.return_value = mock_img
    mock_pil_image.LANCZOS = 1
    mock_pil = MagicMock()
    mock_pil.Image = mock_pil_image

    mock_ocr_instance = MagicMock()
    mock_ocr_instance.classification.return_value = "26862"
    mock_ddddocr = MagicMock()
    mock_ddddocr.DdddOcr.return_value = mock_ocr_instance

    with patch.dict(
        "sys.modules",
        {"ddddocr": mock_ddddocr, "PIL": mock_pil, "PIL.Image": mock_pil_image},
    ):
        result = ProductScraper()._from_exe_canvas(html)
    assert result is not None
    assert result.price == 2686.0
    assert result.availability == "in_stock"
