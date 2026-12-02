import re
from urllib.parse import urlsplit

SHORT_NAME_LENGTH = 3

_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?:(?!-)[\w-]{1,63}(?<!-)\.)+[\w-]{2,63}$")
_NAME_KEY_RE = re.compile(r"[^a-z0-9]")


def normalize_domain(value: str) -> str:
    text = (value or "").strip().lower()
    try:
        host = urlsplit(text if "//" in text else f"//{text}").hostname or ""
    except ValueError:
        return ""
    host = host.rstrip(".")
    host = host[4:] if host.startswith("www.") else host
    return host if is_valid_domain(host) else ""


def is_valid_domain(domain: str) -> bool:
    return bool(_DOMAIN_RE.match(domain))


def domain_suffixes(domain: str) -> list[str]:
    labels = domain.split(".")
    return [".".join(labels[i:]) for i in range(len(labels) - 1)]


def _name_key(name: str | None) -> str:
    return _NAME_KEY_RE.sub("", (name or "").lower())


def name_matches_domain(domain: str, *names: str | None) -> bool:
    labels = domain.split(".")[:-1]
    for key in {_name_key(name) for name in names} - {""}:
        if len(key) <= SHORT_NAME_LENGTH:
            if key in labels:
                return True
        elif any(key in label for label in labels):
            return True
    return False
