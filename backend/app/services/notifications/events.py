"""Domain events raised while scraping; notifiers subscribe to them on the event bus."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


@dataclass(frozen=True)
class LinkContext:
    item_id: int
    item_name: str
    partner_id: int
    partner_name: str
    article: Optional[str]
    url: str
    rrp: Optional[Decimal] = None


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
class TrackedPriceChanged:
    """Price change seen through a tracked URL; goes to admins, not the channel."""

    link: LinkContext
    old_price: Decimal
    new_price: Decimal


@dataclass(frozen=True)
class PriceRejected:
    url: str
    old_price: Optional[Decimal]
    new_price: Decimal
    invalid: bool


@dataclass(frozen=True)
class LinkFailing:
    url: str
    reason: str
    failures: int


@dataclass(frozen=True)
class LinkRecovered:
    url: str
    failures: int


@dataclass(frozen=True)
class LinkDisabled:
    url: str
    detail: str


@dataclass(frozen=True)
class TrackedUrlFailed:
    url: str
