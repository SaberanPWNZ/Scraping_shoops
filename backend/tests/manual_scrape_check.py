import asyncio
import json
import re
import sys

import httpx
from parsel import Selector

sys.path.insert(0, "/app")
from app.services.scraping.product_scraper import ProductScraper  # noqa: E402


async def main():
    s = ProductScraper(timeout=30)

    print("=== EXE.UA ===")
    r = await s.scrape("https://exe.ua/product/p697941/")
    print("title:", getattr(r, "title", None))
    print("price:", getattr(r, "price", None))
    print("availability:", getattr(r, "availability", None))
    print("source:", getattr(r, "raw_data", {}).get("source"))

    print("\n=== WO.UA ===")
    r2 = await s.scrape(
        "https://wo.ua/ua/graficheskiy-planshet-wacom-one-s-bluetooth-ctc4110wlw1b.html"
    )
    print("title:", getattr(r2, "title", None))
    print("price:", getattr(r2, "price", None))
    print("availability:", getattr(r2, "availability", None))
    print("source:", getattr(r2, "raw_data", {}).get("source"))


asyncio.run(main())


async def test_exe():
    print("=== EXE.UA ===")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"  # noqa: E501
    }
    async with httpx.AsyncClient(timeout=30, headers=headers, follow_redirects=True) as c:
        r = await c.get("https://exe.ua/product/p697941/")
        html = r.text
    page = Selector(html)
    blocks = re.findall(r"const data = (\[\[.*?\]\])\s*;", html, re.DOTALL)
    print(f"Canvas blocks: {len(blocks)}")

    # Test OCR on each canvas block
    import io as _io

    import ddddocr
    import PIL.Image

    ocr = ddddocr.DdddOcr(show_ad=False)
    for i, b in enumerate(blocks):
        data = json.loads(b)
        height = len(data)
        width = len(data[0]) if height > 0 else 0
        img = PIL.Image.new("RGB", (width, height))
        pixels = img.load()
        for y in range(height):
            for x in range(width):
                pixels[x, y] = tuple(data[y][x])
        img_big = img.resize((width * 3, height * 3), PIL.Image.LANCZOS)
        buf = _io.BytesIO()
        img_big.save(buf, format="PNG")
        text = ocr.classification(buf.getvalue())
        digits = re.sub(r"\D", "", text or "")
        if len(digits) >= 2:
            digits = digits[:-1]
        print(
            f"  block {i} ({width}x{height}): OCR={text!r} -> digits={digits!r} -> price={float(digits) if digits else None}"  # noqa: E501
        )

    print(
        "itemprop price:",
        [el.attrib.get("content") for el in page.css('[itemprop="price"]')],
    )


async def test_wo():
    print("\n=== WO.UA ===")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
        "Accept-Language": "uk-UA,uk;q=0.9",
    }
    async with httpx.AsyncClient(timeout=30, headers=headers, follow_redirects=True) as c:
        home = await c.get("https://wo.ua/")
        print("Home redirect:", str(home.url))
        candidates = [
            "https://wo.ua/ua/product/wacom-one-s-bluetooth/",
            "https://wo.ua/ua/wacom-one-s-bluetooth/",
        ]
        for u in candidates:
            r = await c.get(u)
            print(f"{u} -> {r.status_code}")


asyncio.run(test_exe())
asyncio.run(test_wo())
