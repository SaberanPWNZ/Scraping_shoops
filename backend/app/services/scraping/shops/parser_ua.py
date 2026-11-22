import json
import logging
import re
from typing import Optional

from scrapling import Selector


from app.services.scraping.product_scraper import ScrapedProduct, _normalize_availability
from app.services.scraping.shops.base import HtmlShopStrategy

logger = logging.getLogger(__name__)


def extract_parser_canvas(html: str) -> Optional[ScrapedProduct]:
    try:
        import io as _io
        import ddddocr
        import PIL.Image

        blocks = re.findall(r"const data = (\[\[.*?\]\])\s*;", html, re.DOTALL)
        if not blocks:
            return None

        data = json.loads(blocks[0])
        height = len(data)
        width = len(data[0]) if height > 0 else 0
        if not width or not height:
            return None

        img = PIL.Image.new("RGB", (width, height))
        pixels = img.load()
        for y in range(height):
            for x in range(width):
                pixels[x, y] = tuple(data[y][x])

        img = img.resize((width * 3, height * 3), PIL.Image.LANCZOS)
        buf = _io.BytesIO()
        img.save(buf, format="PNG")

        ocr = ddddocr.DdddOcr(show_ad=False)
        text = ocr.classification(buf.getvalue())
        digits = re.sub(r"\D", "", text or "")
        if len(digits) >= 2:
            digits = digits[:-1]
        price = float(digits) if digits else None
    except Exception as e:
        logger.error("parser.ua canvas extraction failed: %s", e)
        return None

    try:
        page = Selector(html)
        h1 = page.css("h1").first
        title = h1.text.strip() if h1 else ""
        if not title:
            og = page.css('meta[property="og:title"]').first
            title = (og.attrib.get("content") or "") if og else ""
        if title:
            title = re.sub(r"\s*—.*$", "", title).strip()

        availability = "unknown"
        avail_el = page.css('[itemprop="availability"]').first
        if avail_el:
            val = (
                avail_el.attrib.get("href") or avail_el.attrib.get("content") or avail_el.text or ""
            ).strip()
            if val:
                availability = _normalize_availability(val)

        article = None
        articul_el = page.css(".articul").first
        if articul_el:
            raw = (articul_el.text or "").strip()
            article = re.sub(
                r"^(Код|Артикул|SKU|Code)[:：\s]+", "", raw, flags=re.IGNORECASE
            ).strip()
            if not article or len(article) > 50:
                article = None

        description = None
        desc_el = page.css(".pp_short_description").first
        if desc_el:
            raw_desc = (desc_el.text or "").strip()
            if raw_desc:
                description = raw_desc[:500]

        image = None
        og_img = page.css('meta[property="og:image"]').first
        if og_img:
            image = og_img.attrib.get("content")
    except Exception as e:
        logger.error("parser.ua page parse failed: %s", e)
        title = ""
        availability = "unknown"
        article = None
        description = None
        image = None

    return ScrapedProduct(
        title=title or "parser.ua product",
        price=price,
        article=article,
        availability=availability,
        image_url=image,
        description=description,
        raw_data={"source": "parser_canvas"},
    )


class ParserUaStrategy(HtmlShopStrategy):
    name = "parser.ua"
    domains = ("parser.ua",)
    impersonate = True

    def extractors(self, scraper):
        return [extract_parser_canvas, *super().extractors(scraper)]
