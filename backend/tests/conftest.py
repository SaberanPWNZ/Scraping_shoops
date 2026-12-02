import json
import os

import pytest

# Settings read ".env" from the working directory, so a run from the repo root would pick up
# real Telegram and Google credentials. Environment variables win over that file.
for _name in (
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "TELEGRAM_ADMIN_IDS",
    "GOOGLE_SHEET_ID",
    "GOOGLE_SHEET_NAME",
    "GOOGLE_SHEET_NAMES",
    "GOOGLE_SHEET_GIDS",
):
    os.environ[_name] = ""
os.environ["DEBUG"] = "False"
os.environ["TELEGRAM_DIGEST_MINUTES"] = "0"


@pytest.fixture
def parserUaCanvasHtml():
    pixel_data = [[[255, 255, 255]] * 10 for _ in range(5)]
    canvas_json = json.dumps(pixel_data)
    og_image = "https://parser.ua/wa-data/public/shop/products/56/32/993256/images/img.jpg"
    return f"""<html>
<head>
<meta property="og:title" content="Ноутбук Dream Machines RG5070 — заказать, купити | parser.ua">
<meta property="og:image" content="{og_image}">
</head>
<body>
<h1>Ноутбук Dream Machines RG5070</h1>
<div itemprop="offers" itemscope itemtype="http://schema.org/Offer">
  <meta itemprop="priceCurrency" content="UAH">
  <link itemprop="availability" href="http://schema.org/InStock" />
</div>
<span class="articul">Код: 993256</span>
<div class="pp_short_description">Ноутбук Dream Machines RG5070-15, DOS, чорний</div>
<div class="prices">
  <span class="price nowrap">
    <canvas id="canvas_renderCanvas_abc" width="161" height="43"></canvas>
    <script>
      (function(){{
        const data = {canvas_json};
        const canvas = document.getElementById('canvas_renderCanvas_abc');
        const ctx = canvas.getContext('2d');
        const imgData = ctx.createImageData({{}});
        for (let y = 0; y < data.length; y++) {{
          for (let x = 0; x < data[y].length; x++) {{
            const i = (y * data[y].length + x) * 4;
            imgData.data[i] = data[y][x][0];
          }}
        }}
        ctx.putImageData(imgData, 0, 0);
      }})();
    </script>
  </span>
</div>
</body></html>"""


@pytest.fixture
def productJsonldHtml():
    json_ld = json.dumps(
        {
            "@context": "https://schema.org/",
            "@type": "Product",
            "name": "Test Laptop",
            "sku": "TL-001",
            "gtin13": "1234567890123",
            "image": "https://example.com/image.jpg",
            "description": "A great laptop",
            "offers": {
                "@type": "Offer",
                "price": "25999",
                "priceCurrency": "UAH",
                "availability": "https://schema.org/InStock",
            },
        }
    )
    return f"""<html><head>
<script type="application/ld+json">{json_ld}</script>
</head><body><h1>Test Laptop</h1></body></html>"""


@pytest.fixture
def productCssHtml():
    return """<html>
<head>
<meta property="og:title" content="Samsung Monitor 27">
<meta property="og:image" content="https://example.com/monitor.jpg">
</head>
<body><h1>Samsung Monitor 27</h1>
<span itemprop="price" content="8999">8 999 грн</span>
<link itemprop="availability" href="https://schema.org/InStock" />
<span itemprop="sku">SM-27-001</span>
</body></html>"""


@pytest.fixture
def mainframeProductHtml():
    json_ld = json.dumps(
        {
            "@context": "https://schema.org/",
            "@type": "Product",
            "name": "Миша Razer Orochi V2 Wireless White (RZ01-03730400-R3G1)",
            "image": [
                "https://mainframe.com.ua/Media/shop-32760/shopExpress/img1.jpg",
                "https://mainframe.com.ua/Media/shop-32760/shopExpress/img2.jpg",
            ],
            "description": "Миша Razer Orochi V2 Wireless White",
            "gtin": "8887910006246",
            "brand": {"@type": "Brand", "name": "Razer"},
            "sku": "RZ01-03730400-R3G1",
            "offers": {
                "@type": "Offer",
                "price": "1699",
                "priceCurrency": "UAH",
                "availability": "http://schema.org/InStock",
                "url": "/shop/misha-razer-orochi-v2-wireless-white-rz01-03730400-r3g1/",
            },
        }
    )
    og_image = "https://mainframe.com.ua/Media/shop-32760/shopExpress/img1.jpg"
    return f"""<html>
<head>
<meta property="og:title" content="Миша Razer Orochi V2 Wireless White (RZ01-03730400-R3G1)">
<meta property="og:image" content="{og_image}">
<script type="application/ld+json">{json_ld}</script>
</head>
<body>
<h1>Миша Razer Orochi V2 Wireless White (RZ01-03730400-R3G1)</h1>
</body></html>"""


@pytest.fixture
def mainframeOutOfStockHtml():
    json_ld = json.dumps(
        {
            "@context": "https://schema.org/",
            "@type": "Product",
            "name": "Клавіатура Test KB-100",
            "sku": "KB-100",
            "offers": {
                "@type": "Offer",
                "price": "999",
                "priceCurrency": "UAH",
                "availability": "http://schema.org/OutOfStock",
            },
        }
    )
    return f"""<html>
<head>
<script type="application/ld+json">{json_ld}</script>
</head>
<body><h1>Клавіатура Test KB-100</h1></body></html>"""


@pytest.fixture
def productMetaHtml():
    return """<html><head>
<meta property="og:title" content="Wireless Mouse">
<meta property="product:price:amount" content="599">
<meta property="og:image" content="https://example.com/mouse.jpg">
</head><body></body></html>"""


@pytest.fixture(autouse=True)
def isolatedRedis():
    from unittest.mock import patch

    from tests.test_price_guard import FakeRedis

    with patch("app.core.redis.get_redis", return_value=FakeRedis()):
        yield


@pytest.fixture(autouse=True)
def publicDns():
    """Tests never hit real DNS; hosts resolve to a public address unless a test says otherwise."""
    from unittest.mock import patch

    with patch("app.core.url_safety._resolve", return_value=["93.184.216.34"]):
        yield
