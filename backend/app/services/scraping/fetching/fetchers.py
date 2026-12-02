from dataclasses import dataclass

from app.services.scraping.fetching.browser import BrowserFetcher
from app.services.scraping.fetching.failures import FailureLog
from app.services.scraping.fetching.http import HttpFetcher
from app.services.scraping.fetching.impersonation import ImpersonatingFetcher


@dataclass
class Fetchers:
    failures: FailureLog
    http: HttpFetcher
    impersonating: ImpersonatingFetcher
    browser: BrowserFetcher
    timeout: int

    @classmethod
    def create(cls, timeout: int = 30, max_retries: int = 2) -> "Fetchers":
        failures = FailureLog()
        return cls(
            failures=failures,
            http=HttpFetcher(failures, timeout, max_retries),
            impersonating=ImpersonatingFetcher(failures, timeout),
            browser=BrowserFetcher(timeout, failures),
            timeout=timeout,
        )
