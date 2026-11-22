import json
from unittest.mock import patch, MagicMock, AsyncMock
from app.services.scraping.product_scraper import (
    ProductScraper,
    _clean_price,
    _normalize_availability,
)
from app.services.scraping.partner_detector import PartnerDetector
from app.services.scraping.shops.exe_ua import extract_exe_canvas
from app.services.scraping.shops.parser_ua import extract_parser_canvas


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
    assert extract_exe_canvas("<html><body>no canvas</body></html>") is None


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
        result = extract_exe_canvas(html)
    assert result is not None
    assert result.price == 2686.0
    assert result.availability == "in_stock"


def testPartnerDetectorRecognizesMainframe():
    assert (
        PartnerDetector.detect_partner("https://mainframe.com.ua/shop/misha-razer/") == "mainframe"
    )


def testMainframeExtractsAllFields(mainframeProductHtml):
    result = ProductScraper()._from_jsonld(mainframeProductHtml)
    assert result is not None
    assert result.title == "Миша Razer Orochi V2 Wireless White (RZ01-03730400-R3G1)"
    assert result.price == 1699.0
    assert result.availability == "in_stock"
    assert result.article == "RZ01-03730400-R3G1"
    assert result.ean == "8887910006246"
    assert result.image_url == "https://mainframe.com.ua/Media/shop-32760/shopExpress/img1.jpg"


def testMainframeOutOfStock(mainframeOutOfStockHtml):
    result = ProductScraper()._from_jsonld(mainframeOutOfStockHtml)
    assert result is not None
    assert result.availability == "out_of_stock"
    assert result.price == 999.0
    assert result.article == "KB-100"


def testPartnerDetectorRecognizesParserUa():
    assert PartnerDetector.detect_partner("https://parser.ua/product/p993256/") == "parser"


def testFromParserCanvasNoData():
    assert extract_parser_canvas("<html><body>no canvas</body></html>") is None


def testFromParserCanvasExtractsAllFields(parserUaCanvasHtml):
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
    mock_ocr_instance.classification.return_value = "999001"
    mock_ddddocr = MagicMock()
    mock_ddddocr.DdddOcr.return_value = mock_ocr_instance

    with patch.dict(
        "sys.modules",
        {"ddddocr": mock_ddddocr, "PIL": mock_pil, "PIL.Image": mock_pil_image},
    ):
        result = extract_parser_canvas(parserUaCanvasHtml)

    assert result is not None
    assert result.price == 99900.0
    assert result.availability == "in_stock"
    assert result.title == "Ноутбук Dream Machines RG5070"
    assert result.article == "993256"
    assert result.description == "Ноутбук Dream Machines RG5070-15, DOS, чорний"
    assert (
        result.image_url
        == "https://parser.ua/wa-data/public/shop/products/56/32/993256/images/img.jpg"
    )
    assert result.raw_data["source"] == "parser_canvas"


def testFromParserCanvasTitleStripsTrailingSuffix(parserUaCanvasHtml):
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
    mock_ocr_instance.classification.return_value = "100001"
    mock_ddddocr = MagicMock()
    mock_ddddocr.DdddOcr.return_value = mock_ocr_instance

    with patch.dict(
        "sys.modules",
        {"ddddocr": mock_ddddocr, "PIL": mock_pil, "PIL.Image": mock_pil_image},
    ):
        result = extract_parser_canvas(parserUaCanvasHtml)

    assert result is not None
    assert "—" not in result.title
    assert "заказать" not in result.title


def testFromParserCanvasOutOfStock():
    pixel_data = [[[255, 255, 255]] * 10 for _ in range(5)]
    canvas_json = json.dumps(pixel_data)
    html = f"""<html>
<head><meta property="og:image" content="https://parser.ua/img.jpg"></head>
<body>
<h1>Товар без наявності</h1>
<link itemprop="availability" href="http://schema.org/OutOfStock" />
<span class="articul">Код: 111222</span>
<div class="prices">
  <canvas id="c1" width="10" height="5"></canvas>
  <script>(function(){{ const data = {canvas_json}; }})();</script>
</div>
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
    mock_ocr_instance.classification.return_value = "50001"
    mock_ddddocr = MagicMock()
    mock_ddddocr.DdddOcr.return_value = mock_ocr_instance

    with patch.dict(
        "sys.modules",
        {"ddddocr": mock_ddddocr, "PIL": mock_pil, "PIL.Image": mock_pil_image},
    ):
        result = extract_parser_canvas(html)

    assert result is not None
    assert result.availability == "out_of_stock"
    assert result.article == "111222"


def testFromParserCanvasNoCanvasFallsThrough():
    html = """<html>
<body>
<h1>Some Product</h1>
<link itemprop="availability" href="http://schema.org/InStock" />
</body></html>"""
    result = extract_parser_canvas(html)
    assert result is None


def testScrapeParserUaRoutesCorrectly():
    import asyncio

    html_content = """<html>
<head><meta property="og:image" content="https://parser.ua/img.jpg"></head>
<body>
<h1>Test Product</h1>
<link itemprop="availability" href="http://schema.org/InStock" />
<span class="articul">Код: 123456</span>
<div class="pp_short_description">Test description</div>
<div class="prices">
  <canvas id="c1" width="10" height="5"></canvas>
  <script>(function(){ const data = [[[255,255,255]]*10 for _ in range(5)]; })();</script>
</div>
</body></html>"""

    scraper = ProductScraper()

    mock_canvas_result = MagicMock()
    mock_canvas_result.raw_data = {"source": "parser_canvas"}
    mock_canvas_result.price = 5000.0
    mock_canvas_result.availability = "in_stock"
    mock_canvas_result.title = "Test Product"

    with (
        patch.object(
            scraper,
            "_fetch_with_impersonation",
            new=AsyncMock(return_value=html_content),
        ),
        patch(
            "app.services.scraping.shops.parser_ua.extract_parser_canvas",
            return_value=mock_canvas_result,
        ),
        patch.object(scraper, "_domain_delay", new=AsyncMock()),
    ):
        result = asyncio.get_event_loop().run_until_complete(
            scraper.scrape("https://parser.ua/product/p993256/")
        )

    assert result is not None
    assert result.raw_data["source"] == "parser_canvas"


def testCleanPriceTakesFirstNumberOnly():
    assert _clean_price("14 999₴ 12 999₴") == 14999.0
    assert _clean_price("від 3 499 до 12 999 ₴") == 3499.0
    assert _clean_price("12 999 ₴") == 12999.0


def _jsonldHtml(data):
    return (
        f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head></html>'
    )


def testFromJsonldOffersListPicksOfferOfThisPage():
    html = _jsonldHtml(
        {
            "@type": "Product",
            "name": "Item",
            "url": "https://shop.com/p/1/",
            "offers": [
                {"@type": "Offer", "url": "https://shop.com/p/2/", "price": "2476"},
                {"@type": "Offer", "url": "https://shop.com/p/1", "price": "2699"},
            ],
        }
    )
    assert ProductScraper()._from_jsonld(html).price == 2699.0


def testFromJsonldOffersListWithoutUrlsPicksFirstInStock():
    html = _jsonldHtml(
        {
            "@type": "Product",
            "name": "Item",
            "offers": [
                {
                    "@type": "Offer",
                    "price": "9999",
                    "availability": "https://schema.org/OutOfStock",
                },
                {"@type": "Offer", "price": "15499", "availability": "https://schema.org/InStock"},
                {"@type": "Offer", "price": "12999", "availability": "https://schema.org/InStock"},
            ],
        }
    )
    result = ProductScraper()._from_jsonld(html)
    assert result.price == 15499.0 and result.availability == "in_stock"


def testFromJsonldStrikethroughPriceBecomesRrp():
    html = _jsonldHtml(
        {
            "@type": "Product",
            "name": "Item",
            "offers": {
                "@type": "Offer",
                "price": 2699,
                "priceSpecification": [
                    {"priceType": "https://schema.org/StrikethroughPrice", "price": 3359},
                    {"price": 2564, "validForMemberTier": {"@id": "#card"}},
                ],
            },
        }
    )
    result = ProductScraper()._from_jsonld(html)
    assert result.price == 2699.0 and result.rrp_price == 3359.0


def testFromJsonldAggregateOfferHighPriceIsNotRrp():
    html = _jsonldHtml(
        {
            "@type": "Product",
            "name": "Item",
            "offers": {"@type": "AggregateOffer", "lowPrice": "9999", "highPrice": "12999"},
        }
    )
    result = ProductScraper()._from_jsonld(html)
    assert result.price == 9999.0 and result.rrp_price is None


def testFromJsonldTypeAsList():
    html = _jsonldHtml(
        {"@type": ["Product"], "name": "Item", "offers": {"@type": "Offer", "price": "500"}}
    )
    assert ProductScraper()._from_jsonld(html).price == 500.0


def testFromCssRozetkaPriceBlock():
    html = (
        "<html><h1>Ноутбук</h1><div class='product-price'>"
        "<p class='product-price__small'>14&nbsp;999₴</p>"
        "<p class='product-price__big'>12&nbsp;999<span>₴</span></p></div></html>"
    )
    result = ProductScraper()._from_css(html)
    assert result.price == 12999.0 and result.rrp_price == 14999.0


def testFromCssSkipsCreditAndOldPrice():
    html = (
        "<html><h1>Ноутбук</h1>"
        "<div class='card-block__price-credit'>від 1 083 ₴/міс</div>"
        "<div class='card-block__price-old'>14 999 ₴</div>"
        "<div class='card-block__price-summ'>12 999 <span>₴</span></div></html>"
    )
    result = ProductScraper()._from_css(html)
    assert result.price == 12999.0 and result.rrp_price == 14999.0


def _fetchWith(responses):
    import asyncio

    import httpx

    from app.services.scraping.product_scraper import ProductScraper

    url = "https://shop.com/p/1"
    scraper = ProductScraper(max_retries=3)
    mock_get = AsyncMock(
        side_effect=[
            httpx.Response(code, text=text, request=httpx.Request("GET", url))
            for code, text in responses
        ]
    )
    with (
        patch.object(httpx.AsyncClient, "get", mock_get),
        patch("app.services.scraping.product_scraper.asyncio.sleep", new=AsyncMock()),
    ):
        html = asyncio.run(scraper._fetch(url))
    return scraper, html, mock_get


def testFetchNotFoundStopsWithoutRetry():
    from app.services.scraping.product_scraper import FailureKind

    scraper, html, mock_get = _fetchWith([(404, "")])
    assert html is None
    assert scraper.last_failure.kind == FailureKind.NOT_FOUND
    assert mock_get.await_count == 1


def testFetchForbiddenIsBlocked():
    from app.services.scraping.product_scraper import FailureKind

    scraper, html, mock_get = _fetchWith([(403, "")])
    assert html is None and scraper.last_failure.kind == FailureKind.BLOCKED
    assert mock_get.await_count == 1


def testFetchServerErrorRetriesThenTransient():
    from app.services.scraping.product_scraper import FailureKind

    scraper, html, mock_get = _fetchWith([(500, ""), (502, ""), (500, "")])
    assert html is None and scraper.last_failure.kind == FailureKind.TRANSIENT
    assert mock_get.await_count == 3


def testFetchRecoversAfterServerError():
    scraper, html, _ = _fetchWith([(500, ""), (200, "<html>ok</html>")])
    assert html == "<html>ok</html>"


def testFetchChallengePageIsBlocked():
    from app.services.scraping.product_scraper import FailureKind

    page = "<html><head><title>Just a moment...</title></head></html>"
    scraper, html, _ = _fetchWith([(200, page)])
    assert html is None and scraper.last_failure.kind == FailureKind.BLOCKED


def testScrapeBlockedPenalizesDomain():
    import asyncio

    from app.services.scraping.product_scraper import FailureKind, ProductScraper

    scraper = ProductScraper()

    async def blocked(url):
        scraper._note_failure(FailureKind.BLOCKED, "HTTP 403", 403)
        return None

    with (
        patch.object(scraper, "_scrape", side_effect=blocked),
        patch("app.services.scraping.rate_limiter.penalize_domain") as mock_penalize,
    ):
        assert asyncio.run(scraper.scrape("https://rozetka.com.ua/p1/")) is None
    mock_penalize.assert_called_once_with("https://rozetka.com.ua/p1/")
