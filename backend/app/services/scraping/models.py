from dataclasses import dataclass, field
from enum import StrEnum

FALLBACK_EXTRACTORS = frozenset({"css", "og_meta"})


@dataclass
class ScrapedProduct:
    title: str
    price: float | None = None
    rrp_price: float | None = None
    article: str | None = None
    ean: str | None = None
    availability: str | None = None
    image_url: str | None = None
    description: str | None = None
    raw_data: dict = field(default_factory=dict)


class FailureKind(StrEnum):
    TRANSIENT = "transient"
    BLOCKED = "blocked"
    NOT_FOUND = "not_found"
    PARSE = "parse"
    UNSAFE = "unsafe"


@dataclass
class FetchFailure:
    kind: FailureKind
    detail: str
    status: int | None = None


def extractor_name(product: ScrapedProduct) -> str:
    source = (product.raw_data or {}).get("source")
    if isinstance(source, str) and source:
        return source[:40]
    return "jsonld" if product.raw_data else "unknown"


def is_unrecognized(product: ScrapedProduct) -> bool:
    return product.price is None and (product.availability or "unknown") == "unknown"
