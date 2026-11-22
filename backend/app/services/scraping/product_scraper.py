import asyncio
import json
import random
import re
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from urllib.parse import urlparse

import httpx
from scrapling import Selector

from app.core.url_safety import (
    UnsafeRequestError,
    UnsafeURLError,
    avalidate_public_url,
    safe_async_client,
)

logger = logging.getLogger(__name__)

_AVAILABILITY_MAP = {
    "instock": "in_stock",
    "in_stock": "in_stock",
    "http://schema.org/instock": "in_stock",
    "https://schema.org/instock": "in_stock",
    "outofstock": "out_of_stock",
    "out_of_stock": "out_of_stock",
    "http://schema.org/outofstock": "out_of_stock",
    "https://schema.org/outofstock": "out_of_stock",
    "preorder": "preorder",
    "http://schema.org/preorder": "preorder",
    "https://schema.org/preorder": "preorder",
}

_IN_STOCK_STRINGS = {
    "в наявності",
    "доступно",
    "є в наявності",
    "in stock",
    "disponible",
}
_OUT_OF_STOCK_STRINGS = {
    "немає",
    "недоступно",
    "out of stock",
    "sold out",
    "нет в наличии",
    "закінчився",
    "відсутній",
    "немає в наявності",
}

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",  # noqa: E501
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

_DEFAULT_HEADERS = {
    "User-Agent": _USER_AGENTS[0],
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",  # noqa: E501
    "Accept-Language": "uk-UA,uk;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.google.com/",
}


class FailureKind(str, Enum):
    TRANSIENT = "transient"
    BLOCKED = "blocked"
    NOT_FOUND = "not_found"
    PARSE = "parse"
    UNSAFE = "unsafe"


@dataclass
class FetchFailure:
    kind: FailureKind
    detail: str
    status: Optional[int] = None


def _classify_status(status: int) -> Optional[FailureKind]:
    if status in (404, 410):
        return FailureKind.NOT_FOUND
    if status in (401, 403):
        return FailureKind.BLOCKED
    if status == 429 or status >= 500:
        return FailureKind.TRANSIENT
    if status >= 400:
        return FailureKind.PARSE
    return None


@dataclass
class ScrapedProduct:
    title: str
    price: Optional[float] = None
    rrp_price: Optional[float] = None
    article: Optional[str] = None
    ean: Optional[str] = None
    availability: Optional[str] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    raw_data: dict = field(default_factory=dict)


_PRICE_TOKEN_RE = re.compile(r"\d[\d\s  .,]*")

_NON_PRICE_CLASS_TOKENS = {
    "old",
    "credit",
    "installment",
    "month",
    "monthly",
    "bonus",
    "cashback",
    "economy",
    "percent",
}


def _clean_price(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = _PRICE_TOKEN_RE.search(str(value))
    if not match:
        return None
    try:
        cleaned = re.sub(r"[^\d,.]", "", match.group()).replace(",", ".").strip(".")
        parts = cleaned.split(".")
        if len(parts) > 2:
            cleaned = "".join(parts[:-1]) + "." + parts[-1]
        return float(cleaned) if cleaned else None
    except (ValueError, TypeError):
        return None


def _is_non_price_element(el) -> bool:
    if el.tag in ("del", "s", "strike"):
        return True
    tokens = set(re.split(r"[\s_-]+", (el.attrib.get("class") or "").lower()))
    return bool(tokens & _NON_PRICE_CLASS_TOKENS)


def _offer_type(item: dict) -> set:
    t = item.get("@type")
    return {str(x).lower() for x in (t if isinstance(t, list) else [t]) if x}


def _pick_offer(offers: list, product_url: Optional[str] = None) -> Optional[dict]:
    """The page's own offer, not the cheapest: marketplaces list other sellers and products too."""
    offers = [o for o in offers if isinstance(o, dict)]
    if not offers:
        return None
    if product_url:
        key = product_url.strip().rstrip("/")
        for offer in offers:
            if str(offer.get("url") or "").strip().rstrip("/") == key:
                return offer
    in_stock = [o for o in offers if "instock" in str(o.get("availability", "")).lower()]
    return (in_stock or offers)[0]


def _normalize_availability(value: str) -> str:
    low = value.lower().strip().rstrip("/")
    short = low.split("/")[-1]
    return _AVAILABILITY_MAP.get(short, _AVAILABILITY_MAP.get(low, "unknown"))


class ProductScraper:
    def __init__(self, timeout: int = 30, max_retries: int = 2):
        self._timeout = timeout
        self._max_retries = max_retries
        self._domain_last_request: dict[str, float] = {}
        self.last_failure: Optional[FetchFailure] = None

    def _note_failure(self, kind: FailureKind, detail: str, status: Optional[int] = None) -> None:
        self.last_failure = FetchFailure(kind, detail, status)

    def _note_status(self, url: str, status: int) -> bool:
        """Record a failure for an error status. Returns True when status is an error."""
        kind = _classify_status(status)
        if kind is None:
            return False
        self._note_failure(kind, f"HTTP {status}", status)
        logger.warning("GET %s → HTTP %d (%s)", url, status, kind.value)
        return True

    def _note_httpx_error(self, exc: Exception) -> None:
        if isinstance(exc, UnsafeRequestError):
            self._note_failure(FailureKind.UNSAFE, str(exc))
        elif isinstance(exc, httpx.HTTPStatusError):
            self._note_status(str(exc.request.url), exc.response.status_code)
        else:
            self._note_failure(FailureKind.TRANSIENT, type(exc).__name__)

    async def _domain_delay(self, url: str) -> None:
        from app.services.scraping.rate_limiter import DomainRateLimitedError, reserve_slot

        try:
            wait = reserve_slot(url)
        except DomainRateLimitedError:
            raise
        except Exception as exc:
            logger.warning("Domain rate limiter unavailable, using local delay: %s", exc)
            await self._local_domain_delay(url)
            return
        if wait > 0:
            logger.debug("Domain rate limit: waiting %.1fs for %s", wait, url)
            await asyncio.sleep(wait)

    async def _local_domain_delay(self, url: str) -> None:
        import time

        domain = urlparse(url).netloc
        last = self._domain_last_request.get(domain, 0)
        elapsed = time.monotonic() - last
        delay = random.uniform(1.0, 3.0)
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._domain_last_request[domain] = time.monotonic()

    @staticmethod
    def _is_incapsula_blocked(html: str) -> bool:
        if len(html) > 50_000:
            return False
        return any(
            marker in html
            for marker in (
                "_Incapsula_Resource",
                "Pardon Our Interruption",
                "cf-chl-",
                "<title>Just a moment...</title>",
            )
        )

    async def scrape(self, url: str) -> Optional[ScrapedProduct]:
        from app.services.scraping.rate_limiter import clear_domain_penalty, penalize_domain

        self.last_failure = None
        try:
            await avalidate_public_url(url)
        except UnsafeURLError as exc:
            logger.warning("Refusing to scrape %s: %s", url, exc)
            self._note_failure(FailureKind.UNSAFE, str(exc))
            return None
        result = await self._scrape(url)
        if result:
            self.last_failure = None
            clear_domain_penalty(url)
            return result
        if self.last_failure is None:
            self._note_failure(FailureKind.PARSE, "товар не розпізнано на сторінці")
        if self.last_failure.kind == FailureKind.BLOCKED or self.last_failure.status == 429:
            penalize_domain(url)
        return None

    async def _scrape(self, url: str) -> Optional[ScrapedProduct]:
        from app.services.scraping.shops.registry import get_strategy

        strategy = get_strategy(url)
        logger.info("Scraping (%s): %s", strategy.name, url)
        await self._domain_delay(url)
        return await strategy.scrape(self, url)

    async def _fetch_with_impersonation(self, url: str) -> Optional[str]:
        try:
            from curl_cffi.requests import AsyncSession

            async with AsyncSession() as session:
                response = await session.get(url, impersonate="chrome124", timeout=self._timeout)
                # curl_cffi has no per-redirect hook, so check where the redirects ended up
                await avalidate_public_url(str(response.url))
                if self._note_status(url, response.status_code):
                    return None
                if self._is_incapsula_blocked(response.text):
                    self._note_failure(FailureKind.BLOCKED, "сторінка антибот-захисту")
                    return None
                return response.text
        except UnsafeURLError as e:
            logger.warning("Impersonated fetch redirected to unsafe URL %s: %s", url, e)
            self._note_failure(FailureKind.UNSAFE, str(e))
        except Exception as e:
            logger.warning("Impersonated fetch failed for %s: %s", url, e)
            self._note_failure(FailureKind.TRANSIENT, type(e).__name__)
        return None

    async def _fetch(self, url: str) -> Optional[str]:
        headers = {**_DEFAULT_HEADERS, "User-Agent": random.choice(_USER_AGENTS)}
        for attempt in range(self._max_retries):
            try:
                async with safe_async_client(
                    timeout=self._timeout,
                    headers=headers,
                    follow_redirects=True,
                ) as client:
                    response = await client.get(url)
                    if response.status_code in (429, 503):
                        self._note_status(url, response.status_code)
                        wait = min(2**attempt * 2, 16) + random.uniform(0, 1)
                        logger.warning("Rate limited on %s, waiting %.1fs", url, wait)
                        await asyncio.sleep(wait)
                        continue
                    if self._note_status(url, response.status_code):
                        if self.last_failure.kind != FailureKind.TRANSIENT:
                            return None
                    else:
                        if self._is_incapsula_blocked(response.text):
                            self._note_failure(FailureKind.BLOCKED, "сторінка антибот-захисту")
                            return None
                        logger.debug(
                            "GET %s → HTTP %d (attempt %d/%d)",
                            url,
                            response.status_code,
                            attempt + 1,
                            self._max_retries,
                        )
                        return response.text
            except httpx.HTTPError as e:
                logger.warning("Fetch attempt %d failed for %s: %s", attempt + 1, url, e)
                self._note_httpx_error(e)
            if attempt < self._max_retries - 1:
                await asyncio.sleep(random.uniform(1.0, 2.0))
        return None

    def _from_jsonld(self, html: str) -> Optional[ScrapedProduct]:
        try:
            page = Selector(html)
            for script in page.css('script[type="application/ld+json"]'):
                try:
                    data = json.loads(script.text)
                    candidates = data.get("@graph", [data]) if isinstance(data, dict) else data
                    if not isinstance(candidates, list):
                        candidates = [candidates]
                    for item in candidates:
                        if isinstance(item, dict) and "product" in _offer_type(item):
                            product = self._parse_jsonld(item)
                            if product:
                                logger.debug(
                                    "JSON-LD: price=%s rrp=%s avail=%s title=%.50s",
                                    product.price,
                                    product.rrp_price,
                                    product.availability,
                                    product.title,
                                )
                                return product
                except (json.JSONDecodeError, AttributeError):
                    continue
        except Exception as e:
            logger.error("JSON-LD extraction failed: %s", e)
        return None

    def _parse_jsonld(self, data: dict) -> Optional[ScrapedProduct]:
        title = data.get("name") or ""
        if not title:
            return None

        price = rrp_price = availability = None
        offers = data.get("offers")
        if isinstance(offers, list):
            offers = _pick_offer(offers, data.get("url"))
        if isinstance(offers, dict):
            if "aggregateoffer" in _offer_type(offers):
                nested = offers.get("offers")
                best = _pick_offer(nested, data.get("url")) if isinstance(nested, list) else None
                if best:
                    price = _clean_price(best.get("price"))
                    offers = {**offers, **best}
                else:
                    price = _clean_price(offers.get("lowPrice"))
            else:
                price = _clean_price(offers.get("price"))

                if price is None:
                    _LIST_PRICE_TYPES = {
                        "https://schema.org/listprice",
                        "https://schema.org/msrp",
                        "https://schema.org/strikethroughprice",
                        "strikethroughprice",
                        "listprice",
                        "msrp",
                    }
                    sale_price = None
                    list_price = None
                    specs = offers.get("priceSpecification", [])
                    if isinstance(specs, dict):
                        specs = [specs]
                    if isinstance(specs, list):
                        for spec in specs:
                            if not isinstance(spec, dict):
                                continue
                            pt = (spec.get("priceType") or "").lower().rstrip("/")
                            p = _clean_price(spec.get("price"))
                            if pt in _LIST_PRICE_TYPES:
                                if list_price is None:
                                    list_price = p
                            else:
                                if sale_price is None:
                                    sale_price = p
                    if sale_price is not None:
                        price = sale_price
                        if list_price and list_price > sale_price:
                            rrp_price = list_price
                    elif list_price is not None:
                        price = list_price
                else:
                    _LIST_PRICE_TYPES = {
                        "https://schema.org/listprice",
                        "https://schema.org/msrp",
                        "https://schema.org/strikethroughprice",
                        "strikethroughprice",
                        "listprice",
                        "msrp",
                    }
                    specs = offers.get("priceSpecification", [])
                    if isinstance(specs, dict):
                        specs = [specs]
                    if isinstance(specs, list):
                        for spec in specs:
                            if not isinstance(spec, dict):
                                continue
                            pt = (spec.get("priceType") or "").lower().rstrip("/")
                            p = _clean_price(spec.get("price"))
                            if pt in _LIST_PRICE_TYPES and p and rrp_price is None:
                                rrp_price = p
                            elif p and p > price and rrp_price is None:
                                rrp_price = p

                if rrp_price is None:
                    high = _clean_price(offers.get("highPrice"))
                    if high and price and high > price:
                        rrp_price = high

            availability = _normalize_availability(offers.get("availability", ""))
            logger.debug(
                "JSON-LD offer: type=%r → price=%s rrp=%s avail=%s",
                offers.get("@type"),
                price,
                rrp_price,
                availability,
            )

        image = data.get("image")
        if isinstance(image, list):
            image = image[0]
        if isinstance(image, dict):
            image = image.get("url") or image.get("@id")

        ean = data.get("gtin") or data.get("gtin13") or data.get("gtin8")
        article = data.get("sku") or data.get("mpn") or data.get("productID")

        description = data.get("description", "")
        if isinstance(description, list):
            description = description[0] if description else ""

        return ScrapedProduct(
            title=str(title).strip(),
            price=price,
            rrp_price=rrp_price,
            article=str(article).strip() if article else None,
            ean=str(ean).strip() if ean else None,
            availability=availability,
            image_url=str(image) if image else None,
            description=str(description)[:500] if description else None,
            raw_data=data,
        )

    def _from_meta(self, html: str) -> Optional[ScrapedProduct]:
        try:
            page = Selector(html)

            title_el = (
                page.css('meta[property="og:title"]').first or page.css('meta[name="title"]').first
            )
            title = title_el.attrib.get("content") if title_el else None
            if not title:
                h1 = page.css("h1").first
                title = h1.text.strip() if h1 else None
            if not title:
                return None

            price_el = (
                page.css('meta[property="product:price:amount"]').first
                or page.css('meta[property="og:price:amount"]').first
            )
            price = _clean_price(price_el.attrib.get("content")) if price_el else None

            image_el = page.css('meta[property="og:image"]').first
            image = image_el.attrib.get("content") if image_el else None

            return ScrapedProduct(
                title=title.strip(),
                price=price,
                image_url=image,
                availability="unknown",
                raw_data={"source": "og_meta"},
            )
        except Exception as e:
            logger.error("Meta extraction failed: %s", e)
        return None

    def _from_css(self, html: str) -> Optional[ScrapedProduct]:
        try:
            page = Selector(html)

            h1 = page.css("h1").first
            title = h1.text.strip() if h1 else None
            if not title:
                og = page.css('meta[property="og:title"]').first
                if og:
                    raw = og.attrib.get("content", "") or ""
                    raw = re.sub(r"\s+купити\s+в\s+магазині.*", "", raw, flags=re.IGNORECASE)
                    title = re.sub(r"^купити\s+", "", raw, flags=re.IGNORECASE).strip()
            if not title:
                return None

            price = None
            rrp_price = None

            woo_sale = page.css("p.price ins .woocommerce-Price-amount").first
            woo_regular = page.css("p.price del .woocommerce-Price-amount").first
            if not woo_sale:
                woo_sale = page.css("p.price .woocommerce-Price-amount").first

            if woo_sale:
                price = _clean_price(woo_sale.text)
            if woo_regular:
                rrp_price = _clean_price(woo_regular.text)

            if not price:
                for sel in (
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
                ):
                    for el in page.css(sel):
                        if _is_non_price_element(el):
                            continue
                        raw = (
                            el.attrib.get("content")
                            or el.attrib.get("data-price")
                            or el.get_all_text(separator=" ")
                        )
                        price = _clean_price(raw)
                        if price:
                            logger.debug("CSS %r → price=%s", sel, price)
                            break
                    if price:
                        break

            if not rrp_price and price:
                for sel in (
                    ".product-price__small",
                    '[class*="price-old"]',
                    '[class*="old-price"]',
                    '[class*="price--old"]',
                    '[class*="price_old"]',
                ):
                    el = page.css(sel).first
                    if el:
                        old = _clean_price(el.get_all_text(separator=" "))
                        if old and old > price:
                            rrp_price = old
                            break

            availability = "unknown"

            el = page.css('[itemprop="availability"]').first
            if el:
                val = (el.attrib.get("href") or el.attrib.get("content") or el.text or "").strip()
                if val:
                    availability = _normalize_availability(val)

            if availability == "unknown":
                for sel in (
                    '[class*="in-stock"]',
                    '[class*="instock"]',
                    '[class*="product-in-stock"]',
                ):
                    if page.css(sel).first:
                        availability = "in_stock"
                        break

            if availability == "unknown":
                for sel in ('[class*="avail"]', '[class*="stock"]'):
                    for el in page.css(sel):
                        parent_cls = (
                            el.parent.attrib.get("class", "") if el.parent else ""
                        ).lower()
                        if any(
                            p in parent_cls
                            for p in (
                                "image",
                                "thumbnail",
                                "card",
                                "related",
                                "suggest",
                            )
                        ):
                            continue
                        low = (el.text or "").lower().strip()
                        if low:
                            if any(s in low for s in _IN_STOCK_STRINGS):
                                availability = "in_stock"
                            elif any(s in low for s in _OUT_OF_STOCK_STRINGS):
                                availability = "out_of_stock"
                            break
                    if availability != "unknown":
                        break

            if availability == "unknown":
                for el in page.css("button"):
                    txt = (el.text or "").lower()
                    if any(
                        w in txt
                        for w in (
                            "купити",
                            "купить",
                            "add to cart",
                            "в кошик",
                            "замовити",
                        )
                    ):
                        availability = "in_stock"
                        break

            article = None
            for sel in (
                '[itemprop="sku"]',
                '[class*="article"]',
                '[class*="sku"]',
                '[class*="code"]',
            ):
                el = page.css(sel).first
                if el:
                    text = re.sub(
                        r"^(Артикул|SKU|Код|Article)[:：\s]+",
                        "",
                        el.text or "",
                        flags=re.IGNORECASE,
                    ).strip()
                    if text and len(text) < 50:
                        article = text
                        break

            image = None
            og = page.css('meta[property="og:image"]').first
            if og:
                image = og.attrib.get("content")
            if not image:
                img = (
                    page.css('[class*="product"] img').first
                    or page.css('[class*="gallery"] img').first
                )
                if img:
                    image = img.attrib.get("src")

            logger.debug(
                "CSS extracted: price=%s avail=%s title=%.50s",
                price,
                availability,
                title,
            )
            return ScrapedProduct(
                title=title,
                price=price,
                rrp_price=rrp_price,
                article=article,
                availability=availability,
                image_url=image,
                raw_data={"source": "css"},
            )
        except Exception as e:
            logger.error("CSS extraction failed: %s", e)
        return None
