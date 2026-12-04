from datetime import datetime
from decimal import Decimal

from pydantic import ConfigDict, Field

from app.domain.link_health import LinkHealth, link_health_fields
from app.schemas.common import Schema


def _money(value) -> float | None:
    return float(value) if value else None


class ItemBase(Schema):
    name: str = Field(..., max_length=255)
    description: str | None = None
    original_url: str | None = None
    image_url: str | None = None
    category: str | None = None
    brand: str | None = None
    model: str | None = None
    article: str | None = None
    rrp_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    status: str | None = None
    ean: str | None = None
    warranty: str | None = None
    device_type: str | None = None


class ItemCreate(ItemBase):
    pass


class ItemUpdate(Schema):
    name: str | None = None
    description: str | None = None
    original_url: str | None = None
    image_url: str | None = None
    category: str | None = None
    brand: str | None = None
    model: str | None = None
    article: str | None = None
    rrp_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    status: str | None = None
    ean: str | None = None
    warranty: str | None = None
    device_type: str | None = None


class ItemInDB(ItemBase):
    id: int
    missing_from_source_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemResponse(ItemInDB):
    pass


class ItemListOut(Schema):
    id: int
    name: str
    article: str | None = None
    brand: str | None = None
    ean: str | None = None
    rrp_price: float | None = None
    wholesale_price: float | None = None
    status: str | None = None
    any_available: bool | None = None
    partner_link_count: int = 0
    device_type: str | None = None
    missing_from_source_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_item(cls, item) -> "ItemListOut":
        return cls(
            id=item.id,
            name=item.name,
            article=item.article,
            brand=item.brand,
            ean=item.ean,
            rrp_price=_money(item.rrp_price),
            wholesale_price=_money(item.wholesale_price),
            status=item.status,
            any_available=any(p.is_available for p in item.prices) if item.prices else None,
            partner_link_count=sum(1 for link in item.partner_links if link.is_active),
            device_type=item.device_type,
            missing_from_source_at=item.missing_from_source_at,
        )


class PartnerPriceOut(Schema):
    link_id: int | None = None
    partner_id: int
    partner_name: str
    partner_slug: str
    price: float | None = None
    is_available: bool = False
    partner_url: str | None = None
    partner_article: str | None = None
    last_checked: datetime | None = None
    health: LinkHealth | None = None
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0

    @classmethod
    def from_partner_price(cls, pp) -> "PartnerPriceOut":
        price, link = pp.price, pp.link
        link_fields = {}
        if link is not None:
            link_fields = {
                "link_id": link.id,
                "partner_url": link.partner_url,
                "partner_article": link.partner_article,
                **link_health_fields(link),
            }
        return cls(
            partner_id=pp.partner.id,
            partner_name=pp.partner.name,
            partner_slug=pp.partner.slug,
            price=_money(price.price) if price else None,
            is_available=price.is_available if price else False,
            last_checked=price.last_checked if price else None,
            **link_fields,
        )


class ItemDetailOut(Schema):
    id: int
    name: str
    description: str | None = None
    original_url: str | None = None
    image_url: str | None = None
    category: str | None = None
    brand: str | None = None
    model: str | None = None
    article: str | None = None
    rrp_price: float | None = None
    wholesale_price: float | None = None
    status: str | None = None
    ean: str | None = None
    warranty: str | None = None
    device_type: str | None = None
    missing_from_source_at: datetime | None = None
    partner_prices: list[PartnerPriceOut]

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_item(cls, item, partner_prices) -> "ItemDetailOut":
        return cls(
            id=item.id,
            name=item.name,
            description=item.description,
            original_url=item.original_url,
            image_url=item.image_url,
            category=item.category,
            brand=item.brand,
            model=item.model,
            article=item.article,
            rrp_price=_money(item.rrp_price),
            wholesale_price=_money(item.wholesale_price),
            status=item.status,
            ean=item.ean,
            warranty=item.warranty,
            device_type=item.device_type,
            missing_from_source_at=item.missing_from_source_at,
            partner_prices=[PartnerPriceOut.from_partner_price(pp) for pp in partner_prices],
        )


class PriceHistoryPointOut(Schema):
    partner_id: int
    partner_name: str
    price: float
    is_available: bool
    recorded_at: datetime

    @classmethod
    def from_record(cls, record, partner_name: str) -> "PriceHistoryPointOut":
        return cls(
            partner_id=record.partner_id,
            partner_name=partner_name,
            price=float(record.price),
            is_available=record.is_available,
            recorded_at=record.recorded_at,
        )


class RrpChangeOut(Schema):
    valid_from: datetime
    rrp_price: float | None


class PartnerInsight(Schema):
    partner_id: int
    partner_name: str
    min_30d: float | None = None
    avg_90d: float | None = None
    current_price: float | None = None
    below_avg_90d: bool = False


class PriceInsightsOut(Schema):
    partners: list[PartnerInsight]


class BulkScrapeIn(Schema):
    item_ids: list[int] = []


class DumpingRowOut(Schema):
    item_id: int
    article: str | None = None
    name: str
    brand: str | None = None
    rrp_price: float
    wholesale_price: float | None = None
    partner_price: float
    diff: float
    below_wholesale: bool = False
    is_available: bool
    partner_id: int
    partner_name: str

    @classmethod
    def from_row(cls, row) -> "DumpingRowOut":
        rrp, price = float(row.rrp_price), float(row.price)
        wholesale = _money(row.wholesale_price)
        return cls(
            item_id=row.item_id,
            article=row.article,
            name=row.name,
            brand=row.brand,
            rrp_price=rrp,
            wholesale_price=wholesale,
            partner_price=price,
            diff=round(price - rrp, 2),
            below_wholesale=wholesale is not None and price < wholesale,
            is_available=row.is_available,
            partner_id=row.partner_id,
            partner_name=row.partner_name,
        )
