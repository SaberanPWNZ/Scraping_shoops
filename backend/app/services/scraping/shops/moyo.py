import logging
import random
from typing import Optional
from urllib.parse import urlparse

import httpx


from app.core.url_safety import safe_async_client
from app.services.scraping.product_scraper import _DEFAULT_HEADERS, _USER_AGENTS, ScrapedProduct
from app.services.scraping.shops.base import HtmlShopStrategy

logger = logging.getLogger(__name__)


async def scrape_moyo(scraper, url: str) -> Optional[ScrapedProduct]:
    headers = {**_DEFAULT_HEADERS, "User-Agent": random.choice(_USER_AGENTS)}
    try:
        async with safe_async_client(
            timeout=scraper._timeout, headers=headers, follow_redirects=True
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
        scraper._note_httpx_error(e)
        return None
    result = scraper._from_jsonld(html) or scraper._from_css(html) or scraper._from_meta(html)
    if result:
        logger.info(
            "Scraped moyo.ua: source=%s price=%s avail=%s title=%.50s",
            result.raw_data.get("source"),
            result.price,
            result.availability,
            result.title,
        )
    return result


class MoyoStrategy(HtmlShopStrategy):
    name = "moyo"
    domains = ("moyo.ua",)

    async def scrape(self, scraper, url: str) -> Optional[ScrapedProduct]:
        return await scrape_moyo(scraper, url)
