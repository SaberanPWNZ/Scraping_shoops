import re
from datetime import date, datetime

from pydantic import ConfigDict

from app.core.url_safety import PublicURL
from app.domain.link_health import LinkHealth, link_health_fields
from app.domain.models.partner import Partner
from app.schemas.common import Schema


class PartnerOut(Schema):
    id: int
    name: str
    slug: str
    web_site: str | None = None
    is_active: bool
    logo_url: str | None = None

    @classmethod
    def from_orm_with_logo(cls, partner: "Partner", **extra) -> "PartnerOut":
        if partner.logo and partner.logo.startswith("http"):
            logo = partner.logo
        elif partner.web_site:
            m = re.search(r"https?://([^/]+)", partner.web_site)
            domain = m.group(1) if m else ""
            logo = f"https://www.google.com/s2/favicons?domain={domain}&sz=64" if domain else None
        else:
            logo = None
        return cls(
            id=partner.id,
            name=partner.name,
            slug=partner.slug,
            web_site=partner.web_site,
            is_active=partner.is_active,
            logo_url=logo,
            **extra,
        )

    model_config = ConfigDict(from_attributes=True)


class PartnerDomainOut(Schema):
    id: int
    partner_id: int
    domain: str

    model_config = ConfigDict(from_attributes=True)


class PartnerDomainCreate(Schema):
    domain: str


class PartnerResolveOut(Schema):
    domain: str
    partner: PartnerOut | None = None


class PartnerCreate(Schema):
    name: str
    web_site: str | None = None


class PartnerUpdate(Schema):
    name: str | None = None
    web_site: str | None = None
    is_active: bool | None = None
    logo_url: str | None = None


class PartnerItemOut(Schema):
    id: int
    article: str | None = None
    partner_url: str
    price: float | None = None
    availability: str | None = None
    item_id: int
    item_name: str
    item_rrp_price: float | None = None
    health: LinkHealth | None = None
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0

    @classmethod
    def from_row(cls, row) -> "PartnerItemOut":
        link, item, item_price = row
        price = availability = None
        if item_price:
            price = float(item_price.price) if item_price.price is not None else None
            availability = "in_stock" if item_price.is_available else "out_of_stock"
        return cls(
            id=link.id,
            article=link.partner_article,
            partner_url=link.partner_url,
            price=price,
            availability=availability,
            item_id=item.id,
            item_name=item.name,
            item_rrp_price=float(item.rrp_price) if item.rrp_price else None,
            **link_health_fields(link),
        )


class PartnerDetailOut(PartnerOut):
    items: list[PartnerItemOut]


class LinkCreate(Schema):
    item_id: int
    partner_url: PublicURL
    partner_article: str | None = None


class LinkUpdate(Schema):
    partner_url: PublicURL | None = None
    partner_article: str | None = None


class LinkOut(Schema):
    id: int
    item_id: int
    partner_id: int
    partner_url: str
    partner_article: str | None = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class LinkProblemOut(Schema):
    link_id: int
    item_id: int
    item_name: str
    partner_id: int
    partner_name: str
    partner_slug: str
    partner_url: str
    health: LinkHealth
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0

    @classmethod
    def from_row(cls, row) -> "LinkProblemOut":
        link, item, partner = row
        return cls(
            link_id=link.id,
            item_id=item.id,
            item_name=item.name,
            partner_id=partner.id,
            partner_name=partner.name,
            partner_slug=partner.slug,
            partner_url=link.partner_url,
            **link_health_fields(link),
        )


class ScrapeSampleOut(Schema):
    id: int
    partner_id: int
    partner_name: str
    partner_slug: str
    url: str
    reason: str
    page_size: int
    created_at: datetime

    @classmethod
    def from_row(cls, row) -> "ScrapeSampleOut":
        sample, partner = row
        return cls(
            id=sample.id,
            partner_id=partner.id,
            partner_name=partner.name,
            partner_slug=partner.slug,
            url=sample.url,
            reason=sample.reason,
            page_size=sample.page_size,
            created_at=sample.created_at,
        )


class DumpingItemOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    item_id: int
    article: str | None
    name: str
    price: float
    rrp: float
    deviation_pct: float
    wholesale: float | None
    below_wholesale: bool
    url: str


class WeekStatOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    week_start: date
    observed: int
    below_rrp: int


class RrpViolationOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    item_id: int
    article: str | None
    name: str
    rrp: float
    min_price: float
    max_deviation_pct: float
    started_at: datetime
    ended_at: datetime | None
    evidence_id: int | None


class PartnerReportOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    partner_id: int
    name: str
    slug: str
    generated_at: datetime
    links: int
    in_stock: int
    out_of_stock: int
    no_price: int
    with_rrp: int
    below_rrp: int
    at_rrp: int
    above_rrp: int
    below_wholesale: int
    failing_links: int
    avg_deviation_pct: float | None
    dumping: list[DumpingItemOut]
    weeks: list[WeekStatOut]
    violations: list[RrpViolationOut]
