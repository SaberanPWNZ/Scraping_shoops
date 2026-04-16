import pytest


@pytest.fixture
def productJsonldHtml():
    return """<html><head>
<script type="application/ld+json">{"@context":"https://schema.org/","@type":"Product","name":"Test Laptop","sku":"TL-001","gtin13":"1234567890123","image":"https://example.com/image.jpg","description":"A great laptop","offers":{"@type":"Offer","price":"25999","priceCurrency":"UAH","availability":"https://schema.org/InStock"}}</script>  # noqa: E501
</head><body><h1>Test Laptop</h1></body></html>"""


@pytest.fixture
def productCssHtml():
    return """<html>
<head><meta property="og:title" content="Samsung Monitor 27"><meta property="og:image" content="https://example.com/monitor.jpg"></head>  # noqa: E501
<body><h1>Samsung Monitor 27</h1>
<span itemprop="price" content="8999">8 999 грн</span>
<link itemprop="availability" href="https://schema.org/InStock" />
<span itemprop="sku">SM-27-001</span>
</body></html>"""


@pytest.fixture
def productMetaHtml():
    return """<html><head>
<meta property="og:title" content="Wireless Mouse">
<meta property="product:price:amount" content="599">
<meta property="og:image" content="https://example.com/mouse.jpg">
</head><body></body></html>"""
