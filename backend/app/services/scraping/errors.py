class ScrapeEmptyError(Exception):
    pass


def is_retryable(failure) -> bool:
    return failure is not None and failure.kind.value == "transient"
