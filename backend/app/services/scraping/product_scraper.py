import asyncio
import json
import os
import random
import re
import logging
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from urllib.parse import urlparse

import httpx
from scrapling import Selector

logger = logging.getLogger(__name__)

_COMFY_COOKIES_PATH = os.path.join(tempfile.gettempdir(), "comfy_cookies.json")
_COMFY_SKU_CACHE_PATH = os.path.join(tempfile.gettempdir(), "comfy_sku_cache.json")
_COMFY_API_URL = "https://im.comfy.ua/api/showcase/list"
_COMFY_API_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Origin": "https://comfy.ua",
    "Referer": "https://comfy.ua/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
}


def _load_comfy_cookies() -> list:
    try:
        with open(_COMFY_COOKIES_PATH) as f:
            return json.load(f)
    except Exception:
        return []


def _save_comfy_cookies(cookies: list) -> None:
    try:
        tmp = _COMFY_COOKIES_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(cookies, f)
        os.replace(tmp, _COMFY_COOKIES_PATH)
    except Exception:
        pass


def _load_comfy_sku_cache() -> dict:
    try:
        with open(_COMFY_SKU_CACHE_PATH) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_comfy_sku_cache(cache: dict) -> None:
    try:
        tmp = _COMFY_SKU_CACHE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(cache, f)
        os.replace(tmp, _COMFY_SKU_CACHE_PATH)
    except Exception:
        pass


def _extract_comfy_url_key(url: str) -> str:
    path = urlparse(url).path
    slug = path.rstrip("/").split("/")[-1]
    return slug.replace(".html", "")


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


def _pick_offer(offers: list) -> Optional[dict]:
    offers = [o for o in offers if isinstance(o, dict)]
    if not offers:
        return None
    in_stock = [o for o in offers if "instock" in str(o.get("availability", "")).lower()]
    pool = in_stock or offers
    priced = [o for o in pool if _clean_price(o.get("price")) is not None]
    if not priced:
        return pool[0]
    return min(priced, key=lambda o: _clean_price(o.get("price")))


def _normalize_availability(value: str) -> str:
    low = value.lower().strip().rstrip("/")
    short = low.split("/")[-1]
    return _AVAILABILITY_MAP.get(short, _AVAILABILITY_MAP.get(low, "unknown"))


_BROWSER_SEMAPHORE = asyncio.Semaphore(3)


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
        if isinstance(exc, httpx.HTTPStatusError):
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
        logger.info("Scraping: %s", url)
        await self._domain_delay(url)
        if "comfy.ua" in url:
            result = await self._scrape_comfy(url)
            return result
        if "foxtrot.com.ua" in url:
            result = await self._scrape_foxtrot(url)
            return result
        if "moyo.ua" in url:
            result = await self._scrape_moyo(url)
            return result
        if "parser.ua" in url:
            html = await self._fetch_with_impersonation(url)
            if not html:
                html = await self._fetch(url)
            if html:
                result = (
                    self._from_parser_canvas(html)
                    or self._from_jsonld(html)
                    or self._from_css(html)
                    or self._from_meta(html)
                )
                if result:
                    logger.info(
                        "Scraped parser.ua: source=%s price=%s avail=%s title=%.50s",
                        result.raw_data.get("source"),
                        result.price,
                        result.availability,
                        result.title,
                    )
                    return result
        if "exe.ua" in url:
            html = await self._fetch_with_impersonation(url)
            if not html:
                html = await self._fetch(url)
            if html:
                result = (
                    self._from_exe_canvas(html)
                    or self._from_jsonld(html)
                    or self._from_css(html)
                    or self._from_meta(html)
                )
                if result:
                    logger.info(
                        "Scraped exe.ua: source=%s price=%s avail=%s title=%.50s",
                        result.raw_data.get("source"),
                        result.price,
                        result.availability,
                        result.title,
                    )
                    return result
        if "wo.ua" in url or "lifestore.com.ua" in url:
            html = await self._fetch_with_impersonation(url)
            if not html:
                html = await self._fetch(url)
            if html:
                result = self._from_wo_css(html) or self._from_css(html) or self._from_meta(html)
                if result:
                    logger.info(
                        "Scraped wo/lifestore: source=%s price=%s avail=%s title=%.50s",
                        result.raw_data.get("source"),
                        result.price,
                        result.availability,
                        result.title,
                    )
                    return result
        html = await self._fetch(url)
        if not html:
            logger.warning("No HTML fetched: %s", url)
            return None
        result = self._from_jsonld(html) or self._from_css(html) or self._from_meta(html)
        if result:
            logger.info(
                "Scraped: source=%s price=%s avail=%s title=%.50s",
                result.raw_data.get("source"),
                result.price,
                result.availability,
                result.title,
            )
        else:
            logger.warning("All extraction methods failed: %s", url)
        return result

    async def _scrape_foxtrot(self, url: str) -> Optional[ScrapedProduct]:
        headers = {**_DEFAULT_HEADERS, "User-Agent": random.choice(_USER_AGENTS)}
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, headers=headers, follow_redirects=True
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                original_path = urlparse(url).path.rstrip("/")
                final_path = urlparse(str(response.url)).path.rstrip("/")
                if original_path != final_path:
                    logger.info(
                        "foxtrot.com.ua redirect: %s → %s (out of stock)",
                        url,
                        response.url,
                    )
                    return ScrapedProduct(
                        title="",
                        price=None,
                        availability="out_of_stock",
                        raw_data={
                            "source": "foxtrot_redirect",
                            "redirected_to": str(response.url),
                        },
                    )
                html = response.text
        except httpx.HTTPError as e:
            logger.warning("foxtrot.com.ua fetch failed for %s: %s", url, e)
            self._note_httpx_error(e)
            return None
        result = self._from_jsonld(html) or self._from_css(html) or self._from_meta(html)
        if result:
            logger.info(
                "Scraped foxtrot.com.ua: source=%s price=%s avail=%s title=%.50s",
                result.raw_data.get("source"),
                result.price,
                result.availability,
                result.title,
            )
        return result

    async def _scrape_moyo(self, url: str) -> Optional[ScrapedProduct]:
        headers = {**_DEFAULT_HEADERS, "User-Agent": random.choice(_USER_AGENTS)}
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, headers=headers, follow_redirects=True
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                original_path = urlparse(url).path.rstrip("/")
                final_path = urlparse(str(response.url)).path.rstrip("/")
                if original_path != final_path:
                    logger.info("moyo.ua redirect: %s → %s", url, response.url)
                    return ScrapedProduct(
                        title="",
                        price=None,
                        availability="out_of_stock",
                        raw_data={
                            "source": "moyo_redirect",
                            "redirected_to": str(response.url),
                        },
                    )
                html = response.text
        except httpx.HTTPError as e:
            logger.warning("moyo.ua fetch failed for %s: %s", url, e)
            self._note_httpx_error(e)
            return None
        result = self._from_jsonld(html) or self._from_css(html) or self._from_meta(html)
        if result:
            logger.info(
                "Scraped moyo.ua: source=%s price=%s avail=%s title=%.50s",
                result.raw_data.get("source"),
                result.price,
                result.availability,
                result.title,
            )
        return result

    async def _scrape_comfy(self, url: str) -> Optional[ScrapedProduct]:
        url_key = _extract_comfy_url_key(url)
        sku_cache = _load_comfy_sku_cache()
        sku = sku_cache.get(url_key)
        if sku:
            result = await self._fetch_comfy_api(sku)
            if result:
                logger.info(
                    "Scraped comfy.ua via API: sku=%s price=%s avail=%s title=%.50s",
                    sku,
                    result.price,
                    result.availability,
                    result.title,
                )
                return result
            logger.warning("comfy.ua API failed for sku=%s, falling back to browser", sku)
        html = await self._fetch_with_camoufox(
            url, wait_selector='[class*="price"], script[type="application/ld+json"]'
        )
        if not html or self._is_incapsula_blocked(html):
            html = await self._fetch_with_browser(
                url,
                wait_selector='[class*="price"], script[type="application/ld+json"]',
            )
        if not html:
            logger.warning("comfy.ua all methods failed: %s", url)
            return None
        result = self._from_jsonld(html) or self._from_css(html) or self._from_meta(html)
        if result and result.article:
            sku_cache[url_key] = result.article
            _save_comfy_sku_cache(sku_cache)
            logger.info("comfy.ua cached sku=%s for url_key=%s", result.article, url_key)
        if result:
            logger.info(
                "Scraped comfy.ua via browser: price=%s avail=%s title=%.50s",
                result.price,
                result.availability,
                result.title,
            )
        return result

    async def _fetch_comfy_api(self, sku: str) -> Optional[ScrapedProduct]:
        try:
            payload = {
                "skus": [sku],
                "include": ["prices", "remains", "images"],
            }
            async with httpx.AsyncClient(
                timeout=self._timeout, headers=_COMFY_API_HEADERS
            ) as client:
                response = await client.post(
                    _COMFY_API_URL,
                    params={"storeId": "5", "cityId": "506"},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
            items = data.get("items", [])
            if not items:
                return None
            item = items[0]
            prices = item.get("prices", {})
            remains = item.get("remains", {})
            flags = remains.get("flags", {})
            is_available = flags.get("isAvailable", False)
            images = item.get("images", [])
            image_url = ("https://comfy.ua" + images[0]["url"]) if images else None
            price = prices.get("price")
            old_price = prices.get("oldPrice")
            return ScrapedProduct(
                title=item.get("name", ""),
                price=float(price) if price else None,
                rrp_price=float(old_price) if old_price and old_price != price else None,
                article=str(item.get("sku", "")),
                availability="in_stock" if is_available else "out_of_stock",
                image_url=image_url,
                raw_data={"source": "comfy_api", "sku": item.get("sku")},
            )
        except Exception as e:
            logger.warning("comfy.ua API request failed for sku=%s: %s", sku, e)
        return None

    async def _fetch_with_impersonation(self, url: str) -> Optional[str]:
        try:
            from curl_cffi.requests import AsyncSession

            async with AsyncSession() as session:
                response = await session.get(url, impersonate="chrome124", timeout=self._timeout)
                if self._note_status(url, response.status_code):
                    return None
                if self._is_incapsula_blocked(response.text):
                    self._note_failure(FailureKind.BLOCKED, "сторінка антибот-захисту")
                    return None
                return response.text
        except Exception as e:
            logger.warning("Impersonated fetch failed for %s: %s", url, e)
            self._note_failure(FailureKind.TRANSIENT, type(e).__name__)
        return None

    async def _fetch_with_camoufox(
        self, url: str, wait_selector: Optional[str] = None
    ) -> Optional[str]:
        async with _BROWSER_SEMAPHORE:
            try:
                from camoufox.async_api import AsyncCamoufox

                async with AsyncCamoufox(headless=True, geoip=True, locale="uk-UA") as browser:
                    context = await browser.new_context(locale="uk-UA")
                    cookies = _load_comfy_cookies()
                    if cookies:
                        await context.add_cookies(cookies)
                    page = await context.new_page()
                    await page.goto(
                        url, wait_until="domcontentloaded", timeout=self._timeout * 1000
                    )
                    if wait_selector:
                        try:
                            await page.wait_for_selector(wait_selector, timeout=15_000)
                        except Exception:
                            await page.wait_for_timeout(5000)
                    else:
                        await page.wait_for_load_state("networkidle", timeout=self._timeout * 1000)
                        await page.wait_for_timeout(2000)
                    html = await page.content()
                    saved = await context.cookies()
                    if saved:
                        _save_comfy_cookies(saved)
                    if html and not self._is_incapsula_blocked(html):
                        return html
                    logger.warning("Camoufox still blocked for %s", url)
            except Exception as e:
                logger.warning("Camoufox fetch failed for %s: %s", url, e)
        return None

    async def _fetch_with_browser(
        self, url: str, wait_selector: Optional[str] = None
    ) -> Optional[str]:
        async with _BROWSER_SEMAPHORE:
            try:
                from playwright.async_api import async_playwright

                async with async_playwright() as p:
                    browser = await p.chromium.launch(
                        headless=True,
                        args=[
                            "--no-sandbox",
                            "--disable-blink-features=AutomationControlled",
                        ],
                    )
                    context = await browser.new_context(
                        user_agent=random.choice(_USER_AGENTS),
                        locale="uk-UA",
                        viewport={"width": 1920, "height": 1080},
                    )
                    page = await context.new_page()
                    await page.add_init_script(
                        'Object.defineProperty(navigator, "webdriver", {get: () => undefined});'
                    )
                    await page.goto(
                        url, wait_until="domcontentloaded", timeout=self._timeout * 1000
                    )
                    if wait_selector:
                        try:
                            await page.wait_for_selector(wait_selector, timeout=15_000)
                        except Exception:
                            await page.wait_for_timeout(5000)
                    else:
                        await page.wait_for_load_state("networkidle", timeout=self._timeout * 1000)
                        await page.wait_for_timeout(2000)
                    html = await page.content()
                    await browser.close()
                    if html and not self._is_incapsula_blocked(html):
                        return html
                    logger.warning("Browser fetch still blocked for %s", url)
            except Exception as e:
                logger.warning("Browser fetch failed for %s: %s", url, e)
        return None

    async def _fetch(self, url: str) -> Optional[str]:
        headers = {**_DEFAULT_HEADERS, "User-Agent": random.choice(_USER_AGENTS)}
        for attempt in range(self._max_retries):
            try:
                async with httpx.AsyncClient(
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

    def _from_parser_canvas(self, html: str) -> Optional[ScrapedProduct]:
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
                    avail_el.attrib.get("href")
                    or avail_el.attrib.get("content")
                    or avail_el.text
                    or ""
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

    def _from_exe_canvas(self, html: str) -> Optional[ScrapedProduct]:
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
            logger.error("exe.ua canvas extraction failed: %s", e)
            return None

        try:
            page = Selector(html)
            h1 = page.css("h1").first
            title = h1.text.strip() if h1 else ""
            if not title:
                og = page.css('meta[property="og:title"]').first
                title = (og.attrib.get("content") or "") if og else ""

            availability = "unknown"
            avail_el = page.css('[itemprop="availability"]').first
            if avail_el:
                val = (
                    avail_el.attrib.get("href")
                    or avail_el.attrib.get("content")
                    or avail_el.text
                    or ""
                ).strip()
                if val:
                    availability = _normalize_availability(val)
        except Exception as e:
            logger.error("exe.ua page parse failed: %s", e)
            title = ""
            availability = "unknown"

        return ScrapedProduct(
            title=title or "exe.ua product",
            price=price,
            availability=availability,
            raw_data={"source": "exe_canvas"},
        )

    def _from_wo_css(self, html: str) -> Optional[ScrapedProduct]:
        try:
            page = Selector(html)
            price = None
            for sel in (
                "h3.special-price",
                ".special-price",
                "h3.product-price",
                '[class*="PriceAndBuy__price-new"]',
                '[class*="price-current"]',
            ):
                el = page.css(sel).first
                if el:
                    price = _clean_price(el.text)
                    if price:
                        logger.debug("wo/lifestore %r → price=%s", sel, price)
                        break
            if not price:
                return None
            h1 = page.css("h1").first
            title = h1.text.strip() if h1 else ""
            if not title:
                og = page.css('meta[property="og:title"]').first
                title = (og.attrib.get("content") or "") if og else ""
            if not title:
                return None
            availability = "unknown"
            avail_el = page.css('[itemprop="availability"]').first
            if avail_el:
                val = (
                    avail_el.attrib.get("href")
                    or avail_el.attrib.get("content")
                    or avail_el.text
                    or ""
                ).strip()
                if val:
                    availability = _normalize_availability(val)
            if availability == "unknown":
                for el in page.css("button,a"):
                    if any(
                        w in (el.text or "").lower()
                        for w in (
                            "купити",
                            "в кошик",
                            "замовити",
                            "в 1 клік",
                            "add to cart",
                        )
                    ):
                        availability = "in_stock"
                        break
            if availability == "unknown":
                for s in page.css('script[type="application/ld+json"]'):
                    try:
                        d = json.loads(s.text)
                        cands = d.get("@graph", [d]) if isinstance(d, dict) else d
                        if not isinstance(cands, list):
                            cands = [cands]
                        for item in cands:
                            if isinstance(item, dict) and item.get("@type") in (
                                "Product",
                                "product",
                            ):
                                offers = item.get("offers", {})
                                if isinstance(offers, list):
                                    offers = offers[0] if offers else {}
                                avail = offers.get("availability", "")
                                if avail:
                                    availability = _normalize_availability(avail)
                                    break
                    except Exception:
                        pass
            og_img = page.css('meta[property="og:image"]').first
            image = og_img.attrib.get("content") if og_img else None
            logger.debug(
                "wo/lifestore CSS extracted: price=%s avail=%s title=%.50s",
                price,
                availability,
                title,
            )
            return ScrapedProduct(
                title=title,
                price=price,
                availability=availability,
                image_url=image,
                raw_data={"source": "wo_css"},
            )
        except Exception as e:
            logger.error("wo.ua CSS extraction failed: %s", e)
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
            offers = _pick_offer(offers)
        if isinstance(offers, dict):
            if "aggregateoffer" in _offer_type(offers):
                nested = offers.get("offers")
                best = _pick_offer(nested) if isinstance(nested, list) else None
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
