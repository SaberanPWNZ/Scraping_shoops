from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ItemBase(BaseModel):
    name: str = Field(..., max_length=255)
    description: str | None = None
    original_url: str | None = None
    image_url: str | None = None
    category: str | None = None
    brand: str | None = None
    model: str | None = None
    article: str | None = None
    rrp_price: Decimal | None = None
    status: str | None = None
    ean: str | None = None
    warranty: str | None = None
    device_type: str | None = None


class ItemCreate(ItemBase):
    pass


class ItemUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    original_url: str | None = None
    image_url: str | None = None
    category: str | None = None
    brand: str | None = None
    model: str | None = None
    article: str | None = None
    rrp_price: Decimal | None = None
    status: str | None = None
    ean: str | None = None
    warranty: str | None = None
    device_type: str | None = None


class ItemInDB(ItemBase):
    id: int
    created_at: datetime | None = None
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemResponse(ItemInDB):
    pass


class ItemPriceBase(BaseModel):
    price: Decimal
    currency: str = "UAH"
    is_available: bool = True


class ItemPriceCreate(ItemPriceBase):
    item_id: int
    partner_id: int


class ItemPriceInDB(ItemPriceBase):
    id: int
    item_id: int
    partner_id: int
    last_checked: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemPriceResponse(ItemPriceInDB):
    pass


class ItemPartnerLinkBase(BaseModel):
    partner_article: str | None = None
    partner_url: HttpUrl
    is_active: bool = True


class ItemPartnerLinkCreate(ItemPartnerLinkBase):
    item_id: int
    partner_id: int


class ItemPartnerLinkInDB(ItemPartnerLinkBase):
    id: int
    item_id: int
    partner_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemPartnerLinkResponse(ItemPartnerLinkInDB):
    pass


class ScrapingTaskBase(BaseModel):
    name: str = Field(..., max_length=255)
    url: HttpUrl


class ScrapingTaskCreate(ScrapingTaskBase):
    pass


class ScrapingTaskInDB(ScrapingTaskBase):
    id: int
    status: str
    created_by_id: int
    items_found: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ScrapingTaskResponse(ScrapingTaskInDB):
    pass
