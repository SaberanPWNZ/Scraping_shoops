from datetime import datetime
from typing import Optional
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ItemBase(BaseModel):
    name: str = Field(..., max_length=255)
    description: Optional[str] = None
    original_url: Optional[str] = None
    image_url: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    article: Optional[str] = None
    rrp_price: Optional[Decimal] = None
    status: Optional[str] = None
    ean: Optional[str] = None
    warranty: Optional[str] = None
    device_type: Optional[str] = None


class ItemCreate(ItemBase):
    pass


class ItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    original_url: Optional[str] = None
    image_url: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    article: Optional[str] = None
    rrp_price: Optional[Decimal] = None
    status: Optional[str] = None
    ean: Optional[str] = None
    warranty: Optional[str] = None
    device_type: Optional[str] = None


class ItemInDB(ItemBase):
    id: int
    created_at: Optional[datetime] = None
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
    partner_article: Optional[str] = None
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
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ScrapingTaskResponse(ScrapingTaskInDB):
    pass
