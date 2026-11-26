class ScrapeEmptyError(Exception):
    """A scrape failed in a way worth retrying (timeouts, 429, 5xx)."""


def is_retryable(failure) -> bool:
    return failure is not None and failure.kind.value == "transient"
