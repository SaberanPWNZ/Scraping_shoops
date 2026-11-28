import logging
import re

from scrapling import Selector

from app.services.scraping.extraction.canvas import canvas_pixels, read_canvas_price
from app.services.scraping.extraction.page import h1_or_og_title, itemprop_availability, og_image
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.shops.base import DEFAULT_EXTRACTORS, HtmlShopStrategy

logger = logging.getLogger(__name__)

_ARTICLE_LABEL_RE = re.compile(r"^(Код|Артикул|SKU|Code)[:：\s]+", re.IGNORECASE)


def _canvas_price(html: str, shop: str) -> tuple[bool, float | None]:
    try:
        pixels = canvas_pixels(html)
        if pixels is None:
            return False, None
        return True, read_canvas_price(pixels)
    except Exception as exc:
        logger.error("%s canvas extraction failed: %s", shop, exc)
        return False, None


def extract_exe_canvas(html: str) -> ScrapedProduct | None:
    found, price = _canvas_price(html, "exe.ua")
    if not found:
        return None
    try:
        page = Selector(html)
        title, availability = h1_or_og_title(page), itemprop_availability(page)
    except Exception as exc:
        logger.error("exe.ua page parse failed: %s", exc)
        title, availability = "", "unknown"
    return ScrapedProduct(
        title=title or "exe.ua product",
        price=price,
        availability=availability,
        raw_data={"source": "exe_canvas"},
    )


def _parser_article(page: Selector) -> str | None:
    el = page.css(".articul").first
    if not el:
        return None
    article = _ARTICLE_LABEL_RE.sub("", (el.text or "").strip()).strip()
    return article if article and len(article) <= 50 else None


def _parser_description(page: Selector) -> str | None:
    el = page.css(".pp_short_description").first
    text = (el.text or "").strip() if el else ""
    return text[:500] if text else None


def extract_parser_canvas(html: str) -> ScrapedProduct | None:
    found, price = _canvas_price(html, "parser.ua")
    if not found:
        return None
    try:
        page = Selector(html)
        title = re.sub(r"\s*—.*$", "", h1_or_og_title(page)).strip()
        fields = {
            "article": _parser_article(page),
            "availability": itemprop_availability(page),
            "image_url": og_image(page),
            "description": _parser_description(page),
        }
    except Exception as exc:
        logger.error("parser.ua page parse failed: %s", exc)
        title, fields = "", {"availability": "unknown"}
    return ScrapedProduct(
        title=title or "parser.ua product",
        price=price,
        raw_data={"source": "parser_canvas"},
        **fields,
    )


class ExeUaStrategy(HtmlShopStrategy):
    name = "exe.ua"
    domains = ("exe.ua",)
    impersonate = True
    extractors = (extract_exe_canvas, *DEFAULT_EXTRACTORS)


class ParserUaStrategy(HtmlShopStrategy):
    name = "parser.ua"
    domains = ("parser.ua",)
    impersonate = True
    extractors = (extract_parser_canvas, *DEFAULT_EXTRACTORS)
