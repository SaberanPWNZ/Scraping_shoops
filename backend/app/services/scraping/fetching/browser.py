import asyncio
import logging
from typing import Protocol

from app.services.scraping.fetching.blocking import is_challenge_page
from app.services.scraping.fetching.failures import FailureLog
from app.services.scraping.fetching.headers import random_user_agent

logger = logging.getLogger(__name__)

_SELECTOR_WAIT_MS = 15_000
_SELECTOR_FALLBACK_WAIT_MS = 5_000
_IDLE_SETTLE_MS = 2_000
_BROWSERS = asyncio.Semaphore(3)


class CookieStore(Protocol):
    def load(self) -> list: ...

    def save(self, cookies: list) -> None: ...


class BrowserFetcher:
    def __init__(self, timeout: int, failures: FailureLog | None = None):
        self._timeout_ms = timeout * 1000
        self._failures = failures or FailureLog()

    async def fetch_with_camoufox(
        self, url: str, wait_selector: str | None = None, cookies: CookieStore | None = None
    ) -> str | None:
        async with _BROWSERS:
            try:
                from camoufox.async_api import AsyncCamoufox

                async with AsyncCamoufox(headless=True, geoip=True, locale="uk-UA") as browser:
                    context = await browser.new_context(locale="uk-UA")
                    saved = cookies.load() if cookies else []
                    if saved:
                        await context.add_cookies(saved)
                    page = await context.new_page()
                    html = await self._load(page, url, wait_selector)
                    if cookies:
                        fresh = await context.cookies()
                        if fresh:
                            cookies.save(fresh)
                    if html and not is_challenge_page(html):
                        return self._failures.fetched(html)
                    logger.warning("Camoufox still blocked for %s", url)
            except Exception as exc:
                logger.warning("Camoufox fetch failed for %s: %s", url, exc)
        return None

    async def fetch_with_chromium(self, url: str, wait_selector: str | None = None) -> str | None:
        async with _BROWSERS:
            try:
                from playwright.async_api import async_playwright

                async with async_playwright() as playwright:
                    browser = await playwright.chromium.launch(
                        headless=True,
                        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
                    )
                    context = await browser.new_context(
                        user_agent=random_user_agent(),
                        locale="uk-UA",
                        viewport={"width": 1920, "height": 1080},
                    )
                    page = await context.new_page()
                    await page.add_init_script(
                        'Object.defineProperty(navigator, "webdriver", {get: () => undefined});'
                    )
                    html = await self._load(page, url, wait_selector)
                    await browser.close()
                    if html and not is_challenge_page(html):
                        return self._failures.fetched(html)
                    logger.warning("Browser fetch still blocked for %s", url)
            except Exception as exc:
                logger.warning("Browser fetch failed for %s: %s", url, exc)
        return None

    async def _load(self, page, url: str, wait_selector: str | None) -> str:
        await page.goto(url, wait_until="domcontentloaded", timeout=self._timeout_ms)
        if wait_selector:
            try:
                await page.wait_for_selector(wait_selector, timeout=_SELECTOR_WAIT_MS)
            except Exception:
                await page.wait_for_timeout(_SELECTOR_FALLBACK_WAIT_MS)
        else:
            await page.wait_for_load_state("networkidle", timeout=self._timeout_ms)
            await page.wait_for_timeout(_IDLE_SETTLE_MS)
        return await page.content()
