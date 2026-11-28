import logging
import re

from scrapling import Selector

from app.services.scraping.extraction.page import h1_text, itemprop_availability, og_image
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.normalize import clean_price

logger = logging.getLogger(__name__)

_PRICE_SELECTORS = (
    ".product-price__big",
    "h3.special-price",
    ".special-price",
    '[itemprop="price"]',
    '[class*="price-new"]',
    '[class*="price_new"]',
    '[class*="sale-price"]',
    '[class*="discount-price"]',
    "h3.product-price",
    ".product-price",
    "[data-price]",
    '[class*="price"]',
)
_OLD_PRICE_SELECTORS = (
    ".product-price__small",
    '[class*="price-old"]',
    '[class*="old-price"]',
    '[class*="price--old"]',
    '[class*="price_old"]',
)
_NON_PRICE_CLASS_TOKENS = frozenset(
    {"old", "credit", "installment", "month", "monthly", "bonus", "cashback", "economy", "percent"}
)
_IN_STOCK_CLASS_SELECTORS = (
    '[class*="in-stock"]',
    '[class*="instock"]',
    '[class*="product-in-stock"]',
)
_STOCK_TEXT_SELECTORS = ('[class*="avail"]', '[class*="stock"]')
_NOT_MAIN_PRODUCT_PARENTS = ("image", "thumbnail", "card", "related", "suggest")
_IN_STOCK_TEXTS = ("в наявності", "доступно", "є в наявності", "in stock", "disponible")
_OUT_OF_STOCK_TEXTS = (
    "немає",
    "недоступно",
    "out of stock",
    "sold out",
    "нет в наличии",
    "закінчився",
    "відсутній",
    "немає в наявності",
)
_BUY_BUTTON_TEXTS = ("купити", "купить", "add to cart", "в кошик", "замовити")
_ARTICLE_SELECTORS = ('[itemprop="sku"]', '[class*="article"]', '[class*="sku"]', '[class*="code"]')
_ARTICLE_LABEL_RE = re.compile(r"^(Артикул|SKU|Код|Article)[:：\s]+", re.IGNORECASE)


def extract_css(html: str) -> ScrapedProduct | None:
    try:
        page = Selector(html)
        title = _title(page)
        if not title:
            return None
        price, rrp = _woocommerce_prices(page)
        if not price:
            price = _price(page)
        if not rrp and price:
            rrp = _old_price(page, price)
        return ScrapedProduct(
            title=title,
            price=price,
            rrp_price=rrp,
            article=_article(page),
            availability=_availability(page),
            image_url=_image(page),
            raw_data={"source": "css"},
        )
    except Exception as exc:
        logger.error("CSS extraction failed: %s", exc)
    return None


def _title(page: Selector) -> str:
    title = h1_text(page)
    if title:
        return title
    og = page.css('meta[property="og:title"]').first
    if not og:
        return ""
    raw = og.attrib.get("content", "") or ""
    raw = re.sub(r"\s+купити\s+в\s+магазині.*", "", raw, flags=re.IGNORECASE)
    return re.sub(r"^купити\s+", "", raw, flags=re.IGNORECASE).strip()


def _woocommerce_prices(page: Selector) -> tuple[float | None, float | None]:
    sale = page.css("p.price ins .woocommerce-Price-amount").first
    regular = page.css("p.price del .woocommerce-Price-amount").first
    if not sale:
        sale = page.css("p.price .woocommerce-Price-amount").first
    return (
        clean_price(sale.text) if sale else None,
        clean_price(regular.text) if regular else None,
    )


def _is_non_price_element(el) -> bool:
    if el.tag in ("del", "s", "strike"):
        return True
    tokens = set(re.split(r"[\s_-]+", (el.attrib.get("class") or "").lower()))
    return bool(tokens & _NON_PRICE_CLASS_TOKENS)


def _price(page: Selector) -> float | None:
    for selector in _PRICE_SELECTORS:
        for el in page.css(selector):
            if _is_non_price_element(el):
                continue
            raw = el.attrib.get("content") or el.attrib.get("data-price") or el.get_all_text(" ")
            price = clean_price(raw)
            if price:
                return price
    return None


def _old_price(page: Selector, price: float) -> float | None:
    for selector in _OLD_PRICE_SELECTORS:
        el = page.css(selector).first
        if el:
            old = clean_price(el.get_all_text(separator=" "))
            if old and old > price:
                return old
    return None


def _availability(page: Selector) -> str:
    availability = itemprop_availability(page)
    if availability != "unknown":
        return availability
    if any(page.css(selector).first for selector in _IN_STOCK_CLASS_SELECTORS):
        return "in_stock"
    status = _stock_text_status(page)
    if status:
        return status
    for button in page.css("button"):
        if any(word in (button.text or "").lower() for word in _BUY_BUTTON_TEXTS):
            return "in_stock"
    return "unknown"


def _stock_text_status(page: Selector) -> str | None:
    for selector in _STOCK_TEXT_SELECTORS:
        for el in page.css(selector):
            parent_class = (el.parent.attrib.get("class", "") if el.parent else "").lower()
            if any(part in parent_class for part in _NOT_MAIN_PRODUCT_PARENTS):
                continue
            text = (el.text or "").lower().strip()
            if not text:
                continue
            if any(s in text for s in _IN_STOCK_TEXTS):
                return "in_stock"
            if any(s in text for s in _OUT_OF_STOCK_TEXTS):
                return "out_of_stock"
            break
    return None


def _article(page: Selector) -> str | None:
    for selector in _ARTICLE_SELECTORS:
        el = page.css(selector).first
        if el:
            text = _ARTICLE_LABEL_RE.sub("", el.text or "").strip()
            if text and len(text) < 50:
                return text
    return None


def _image(page: Selector) -> str | None:
    image = og_image(page)
    if image:
        return image
    img = page.css('[class*="product"] img').first or page.css('[class*="gallery"] img').first
    return img.attrib.get("src") if img else None
