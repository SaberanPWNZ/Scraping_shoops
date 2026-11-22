import asyncio
import random
import json
import logging
import os
import tempfile
from typing import Optional
from urllib.parse import urlparse

import httpx


from app.services.scraping.product_scraper import ScrapedProduct, _USER_AGENTS
from app.services.scraping.shops.base import ShopStrategy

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


_BROWSER_SEMAPHORE = asyncio.Semaphore(3)


async def scrape_comfy(scraper, url: str) -> Optional[ScrapedProduct]:
    url_key = _extract_comfy_url_key(url)
    sku_cache = _load_comfy_sku_cache()
    sku = sku_cache.get(url_key)
    if sku:
        result = await fetch_comfy_api(scraper, sku)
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
    html = await fetch_with_camoufox(
        scraper, url, wait_selector='[class*="price"], script[type="application/ld+json"]'
    )
    if not html or scraper._is_incapsula_blocked(html):
        html = await fetch_with_browser(
            scraper,
            url,
            wait_selector='[class*="price"], script[type="application/ld+json"]',
        )
    if not html:
        logger.warning("comfy.ua all methods failed: %s", url)
        return None
    result = scraper._from_jsonld(html) or scraper._from_css(html) or scraper._from_meta(html)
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


async def fetch_comfy_api(scraper, sku: str) -> Optional[ScrapedProduct]:
    try:
        payload = {
            "skus": [sku],
            "include": ["prices", "remains", "images"],
        }
        async with httpx.AsyncClient(
            timeout=scraper._timeout, headers=_COMFY_API_HEADERS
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


async def fetch_with_camoufox(
    scraper, url: str, wait_selector: Optional[str] = None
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
                await page.goto(url, wait_until="domcontentloaded", timeout=scraper._timeout * 1000)
                if wait_selector:
                    try:
                        await page.wait_for_selector(wait_selector, timeout=15_000)
                    except Exception:
                        await page.wait_for_timeout(5000)
                else:
                    await page.wait_for_load_state("networkidle", timeout=scraper._timeout * 1000)
                    await page.wait_for_timeout(2000)
                html = await page.content()
                saved = await context.cookies()
                if saved:
                    _save_comfy_cookies(saved)
                if html and not scraper._is_incapsula_blocked(html):
                    return html
                logger.warning("Camoufox still blocked for %s", url)
        except Exception as e:
            logger.warning("Camoufox fetch failed for %s: %s", url, e)
    return None


async def fetch_with_browser(
    scraper, url: str, wait_selector: Optional[str] = None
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
                await page.goto(url, wait_until="domcontentloaded", timeout=scraper._timeout * 1000)
                if wait_selector:
                    try:
                        await page.wait_for_selector(wait_selector, timeout=15_000)
                    except Exception:
                        await page.wait_for_timeout(5000)
                else:
                    await page.wait_for_load_state("networkidle", timeout=scraper._timeout * 1000)
                    await page.wait_for_timeout(2000)
                html = await page.content()
                await browser.close()
                if html and not scraper._is_incapsula_blocked(html):
                    return html
                logger.warning("Browser fetch still blocked for %s", url)
        except Exception as e:
            logger.warning("Browser fetch failed for %s: %s", url, e)
    return None


class ComfyStrategy(ShopStrategy):
    name = "comfy"
    domains = ("comfy.ua",)

    async def scrape(self, scraper, url: str) -> Optional[ScrapedProduct]:
        return await scrape_comfy(scraper, url)
