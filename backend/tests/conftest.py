import json
import pytest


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
def productMetaHtml():
    return """<html><head>
<meta property="og:title" content="Wireless Mouse">
<meta property="product:price:amount" content="599">
<meta property="og:image" content="https://example.com/mouse.jpg">
</head><body></body></html>"""
