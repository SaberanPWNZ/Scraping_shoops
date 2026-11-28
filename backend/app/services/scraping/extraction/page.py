from scrapling import Selector

from app.services.scraping.normalize import normalize_availability


def h1_text(page: Selector) -> str:
    h1 = page.css("h1").first
    return (h1.text or "").strip() if h1 else ""


def meta_content(page: Selector, selector: str) -> str | None:
    el = page.css(selector).first
    return el.attrib.get("content") if el else None


def og_image(page: Selector) -> str | None:
    return meta_content(page, 'meta[property="og:image"]')


def h1_or_og_title(page: Selector) -> str:
    return h1_text(page) or (meta_content(page, 'meta[property="og:title"]') or "")


def itemprop_availability(page: Selector) -> str:
    el = page.css('[itemprop="availability"]').first
    if not el:
        return "unknown"
    value = (el.attrib.get("href") or el.attrib.get("content") or el.text or "").strip()
    return normalize_availability(value) if value else "unknown"
