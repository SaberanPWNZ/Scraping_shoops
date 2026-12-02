import logging

from app.core.url_safety import UnsafeURLError, avalidate_public_url
from app.services.scraping.fetching.blocking import is_challenge_page
from app.services.scraping.fetching.failures import FailureLog
from app.services.scraping.models import FailureKind

logger = logging.getLogger(__name__)


class ImpersonatingFetcher:
    def __init__(self, failures: FailureLog, timeout: int):
        self._failures = failures
        self._timeout = timeout

    async def fetch(self, url: str) -> str | None:
        try:
            from curl_cffi.requests import AsyncSession

            async with AsyncSession() as session:
                response = await session.get(url, impersonate="chrome124", timeout=self._timeout)
                # curl_cffi has no per-redirect hook, so check where the redirects ended up
                await avalidate_public_url(str(response.url))
                if self._failures.note_status(url, response.status_code):
                    return None
                if is_challenge_page(response.text):
                    self._failures.note(FailureKind.BLOCKED, "сторінка антибот-захисту")
                    return None
                return self._failures.fetched(response.text)
        except UnsafeURLError as exc:
            logger.warning("Impersonated fetch redirected to unsafe URL %s: %s", url, exc)
            self._failures.note(FailureKind.UNSAFE, str(exc))
        except Exception as exc:
            logger.warning("Impersonated fetch failed for %s: %s", url, exc)
            self._failures.note(FailureKind.TRANSIENT, type(exc).__name__)
        return None
