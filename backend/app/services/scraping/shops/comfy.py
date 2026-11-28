import json
import logging
import os
import tempfile
from urllib.parse import urlparse

import httpx

from app.services.scraping.fetching.blocking import is_challenge_page
from app.services.scraping.fetching.fetchers import Fetchers
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.shops.base import HtmlShopStrategy

logger = logging.getLogger(__name__)

_API_URL = "https://im.comfy.ua/api/showcase/list"
_API_PARAMS = {"storeId": "5", "cityId": "506"}
_API_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Origin": "https://comfy.ua",
    "Referer": "https://comfy.ua/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",  # noqa: E501
}
_PAGE_READY_SELECTOR = '[class*="price"], script[type="application/ld+json"]'


class JsonFile:
    def __init__(self, name: str, empty):
        self._path = os.path.join(tempfile.gettempdir(), name)
        self._empty = empty

    def load(self):
        try:
            with open(self._path) as f:
                return json.load(f)
        except Exception:
            return self._empty()

    def save(self, value) -> None:
        tmp = self._path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(value, f)
            os.replace(tmp, self._path)
        except Exception as exc:
            logger.warning("Could not save %s: %s", self._path, exc)


_COOKIES = JsonFile("comfy_cookies.json", list)
_SKUS = JsonFile("comfy_sku_cache.json", dict)


def _url_key(url: str) -> str:
    return urlparse(url).path.rstrip("/").split("/")[-1].replace(".html", "")


async def fetch_comfy_api(timeout: int, sku: str) -> ScrapedProduct | None:
    try:
        async with httpx.AsyncClient(timeout=timeout, headers=_API_HEADERS) as client:
            response = await client.post(
                _API_URL,
                params=_API_PARAMS,
                json={"skus": [sku], "include": ["prices", "remains", "images"]},
            )
            response.raise_for_status()
            items = response.json().get("items", [])
    except Exception as exc:
        logger.warning("comfy.ua API request failed for sku=%s: %s", sku, exc)
        return None
    if not items:
        return None
    item = items[0]
    prices = item.get("prices", {})
    price, old_price = prices.get("price"), prices.get("oldPrice")
    available = item.get("remains", {}).get("flags", {}).get("isAvailable", False)
    images = item.get("images", [])
    return ScrapedProduct(
        title=item.get("name", ""),
        price=float(price) if price else None,
        rrp_price=float(old_price) if old_price and old_price != price else None,
        article=str(item.get("sku", "")),
        availability="in_stock" if available else "out_of_stock",
        image_url=("https://comfy.ua" + images[0]["url"]) if images else None,
        raw_data={"source": "comfy_api", "sku": item.get("sku")},
    )


class ComfyStrategy(HtmlShopStrategy):
    name = "comfy"
    domains = ("comfy.ua",)

    async def scrape(self, fetchers: Fetchers, url: str) -> ScrapedProduct | None:
        key = _url_key(url)
        skus = _SKUS.load()
        sku = skus.get(key)
        if sku:
            result = await fetch_comfy_api(fetchers.timeout, sku)
            if result:
                logger.info("Scraped comfy.ua via API: sku=%s price=%s", sku, result.price)
                return result
            logger.warning("comfy.ua API failed for sku=%s, falling back to browser", sku)

        html = await self.fetch_html(fetchers, url)
        if not html:
            return None
        result = self.extract(html)
        if result and result.article:
            skus[key] = result.article
            _SKUS.save(skus)
        return result

    async def fetch_html(self, fetchers: Fetchers, url: str) -> str | None:
        html = await fetchers.browser.fetch_with_camoufox(url, _PAGE_READY_SELECTOR, _COOKIES)
        if not html or is_challenge_page(html):
            html = await fetchers.browser.fetch_with_chromium(url, _PAGE_READY_SELECTOR)
        if not html:
            logger.warning("comfy.ua all methods failed: %s", url)
        return html
