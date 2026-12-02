from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LinkContext:
    item_id: int
    item_name: str
    partner_id: int
    partner_name: str
    article: str | None
    url: str
    rrp: Decimal | None = None


@dataclass(frozen=True)
class PriceChanged:
    link: LinkContext
    old_price: Decimal
    new_price: Decimal


@dataclass(frozen=True)
class AvailabilityChanged:
    link: LinkContext
    old_available: bool
    new_available: bool


@dataclass(frozen=True)
class RrpCrossed:
    """Price moved across the RRP without changing (e.g. RRP itself was edited)."""

    link: LinkContext
    price: Decimal
    below: bool


@dataclass(frozen=True)
class PriceRejected:
    url: str
    old_price: Decimal | None
    new_price: Decimal
    invalid: bool
    title: str = ""


@dataclass(frozen=True)
class LinkFailing:
    url: str
    reason: str
    failures: int
    title: str = ""


@dataclass(frozen=True)
class LinkRecovered:
    url: str
    failures: int
    title: str = ""


@dataclass(frozen=True)
class LinkDisabled:
    url: str
    detail: str
    title: str = ""


@dataclass(frozen=True)
class ShopParserBroken:
    shop: str
    slug: str
    failing: int
    total: int
    url: str
    reason: str
    page: bytes | None = None


@dataclass(frozen=True)
class ShopParserRecovered:
    shop: str


@dataclass(frozen=True)
class UserRegistered:
    email: str
    name: str | None
    phone: str | None
