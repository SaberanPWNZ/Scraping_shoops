_CHALLENGE_MARKERS = (
    "_Incapsula_Resource",
    "Pardon Our Interruption",
    "cf-chl-",
    "<title>Just a moment...</title>",
)
_CHALLENGE_PAGE_MAX_SIZE = 50_000


def is_challenge_page(html: str) -> bool:
    if len(html) > _CHALLENGE_PAGE_MAX_SIZE:
        return False
    return any(marker in html for marker in _CHALLENGE_MARKERS)
