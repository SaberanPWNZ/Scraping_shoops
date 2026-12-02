import logging

import httpx

from app.core.url_safety import UnsafeRequestError
from app.services.scraping.models import FailureKind, FetchFailure

logger = logging.getLogger(__name__)


def classify_status(status: int) -> FailureKind | None:
    if status in (404, 410):
        return FailureKind.NOT_FOUND
    if status in (401, 403):
        return FailureKind.BLOCKED
    if status == 429 or status >= 500:
        return FailureKind.TRANSIENT
    if status >= 400:
        return FailureKind.PARSE
    return None


class FailureLog:
    def __init__(self) -> None:
        self.last: FetchFailure | None = None
        self.page: str | None = None

    def clear(self) -> None:
        self.last = None

    def reset(self) -> None:
        self.last = None
        self.page = None

    def fetched(self, html: str) -> str:
        self.page = html
        return html

    def note(self, kind: FailureKind, detail: str, status: int | None = None) -> None:
        self.last = FetchFailure(kind, detail, status)

    def note_status(self, url: str, status: int) -> bool:
        kind = classify_status(status)
        if kind is None:
            return False
        self.note(kind, f"HTTP {status}", status)
        logger.warning("GET %s → HTTP %d (%s)", url, status, kind.value)
        return True

    def note_http_error(self, exc: Exception) -> None:
        if isinstance(exc, UnsafeRequestError):
            self.note(FailureKind.UNSAFE, str(exc))
        elif isinstance(exc, httpx.HTTPStatusError):
            self.note_status(str(exc.request.url), exc.response.status_code)
        else:
            self.note(FailureKind.TRANSIENT, type(exc).__name__)
