import asyncio
import logging
import random
from dataclasses import dataclass

import httpx

from app.core.url_safety import safe_async_client
from app.services.scraping.fetching.blocking import is_challenge_page
from app.services.scraping.fetching.failures import FailureLog
from app.services.scraping.fetching.headers import browser_headers
from app.services.scraping.models import FailureKind

logger = logging.getLogger(__name__)


@dataclass
class FetchedPage:
    url: str
    html: str


class HttpFetcher:
    def __init__(self, failures: FailureLog, timeout: int, max_retries: int):
        self._failures = failures
        self._timeout = timeout
        self._max_retries = max_retries

    async def fetch(self, url: str) -> str | None:
        headers = browser_headers()
        for attempt in range(self._max_retries):
            try:
                async with safe_async_client(
                    timeout=self._timeout, headers=headers, follow_redirects=True
                ) as client:
                    response = await client.get(url)
            except httpx.HTTPError as exc:
                logger.warning("Fetch attempt %d failed for %s: %s", attempt + 1, url, exc)
                self._failures.note_http_error(exc)
            else:
                if response.status_code in (429, 503):
                    self._failures.note_status(url, response.status_code)
                    wait = min(2**attempt * 2, 16) + random.uniform(0, 1)
                    logger.warning("Rate limited on %s, waiting %.1fs", url, wait)
                    await asyncio.sleep(wait)
                    continue
                if not self._failures.note_status(url, response.status_code):
                    if is_challenge_page(response.text):
                        self._failures.note(FailureKind.BLOCKED, "сторінка антибот-захисту")
                        return None
                    return self._failures.fetched(response.text)
                if self._failures.last.kind != FailureKind.TRANSIENT:
                    return None
            if attempt < self._max_retries - 1:
                await asyncio.sleep(random.uniform(1.0, 2.0))
        return None

    async def fetch_once(self, url: str) -> FetchedPage | None:
        try:
            async with safe_async_client(
                timeout=self._timeout, headers=browser_headers(), follow_redirects=True
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Fetch failed for %s: %s", url, exc)
            self._failures.note_http_error(exc)
            return None
        return FetchedPage(url=str(response.url), html=self._failures.fetched(response.text))
