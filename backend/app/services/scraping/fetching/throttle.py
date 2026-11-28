import asyncio
import logging
import random
import time
from urllib.parse import urlparse

from app.services.scraping.rate_limiter import DomainRateLimitedError, reserve_slot

logger = logging.getLogger(__name__)


class DomainThrottle:
    def __init__(self) -> None:
        self._last_request: dict[str, float] = {}

    async def wait(self, url: str) -> None:
        try:
            wait = reserve_slot(url)
        except DomainRateLimitedError:
            raise
        except Exception as exc:
            logger.warning("Domain rate limiter unavailable, using local delay: %s", exc)
            await self._local_wait(url)
            return
        if wait > 0:
            logger.debug("Domain rate limit: waiting %.1fs for %s", wait, url)
            await asyncio.sleep(wait)

    async def _local_wait(self, url: str) -> None:
        domain = urlparse(url).netloc
        elapsed = time.monotonic() - self._last_request.get(domain, 0)
        delay = random.uniform(1.0, 3.0)
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._last_request[domain] = time.monotonic()
