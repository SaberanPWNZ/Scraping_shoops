"""Item schemas"""

from datetime import datetime
from typing import Optional
from decimal import Decimal
from pydantic import BaseModel, HttpUrl, Field


class ItemBase(BaseModel):
    """Base item schema"""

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
    """Item creation schema"""

    pass


class ItemUpdate(BaseModel):
    """Item update schema"""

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
    """Item in database schema"""

    id: int
    created_at: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class ItemResponse(ItemInDB):
    """Item response schema"""

    pass


# ItemPrice schemas
class ItemPriceBase(BaseModel):
    """Base item price schema"""

    price: Decimal
    currency: str = "UAH"
    is_available: bool = True


class ItemPriceCreate(ItemPriceBase):
    """Item price creation schema"""

    item_id: int
    partner_id: int


class ItemPriceInDB(ItemPriceBase):
    """Item price in database schema"""

    id: int
    item_id: int
    partner_id: int
    last_checked: datetime

    class Config:
        from_attributes = True


class ItemPriceResponse(ItemPriceInDB):
    """Item price response schema"""

    pass


# ItemPartnerLink schemas
class ItemPartnerLinkBase(BaseModel):
    """Base item-partner link schema"""

    partner_article: Optional[str] = None
    partner_url: HttpUrl
    is_active: bool = True


class ItemPartnerLinkCreate(ItemPartnerLinkBase):
    """Item-partner link creation schema"""

    item_id: int
    partner_id: int


class ItemPartnerLinkInDB(ItemPartnerLinkBase):
    """Item-partner link in database schema"""

    id: int
    item_id: int
    partner_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ItemPartnerLinkResponse(ItemPartnerLinkInDB):
    """Item-partner link response schema"""

    pass


# ScrapingTask schemas
class ScrapingTaskBase(BaseModel):
    """Base scraping task schema"""

    name: str = Field(..., max_length=255)
    url: HttpUrl


class ScrapingTaskCreate(ScrapingTaskBase):
    """Scraping task creation schema"""

    pass


class ScrapingTaskInDB(ScrapingTaskBase):
    """Scraping task in database schema"""

    id: int
    status: str
    created_by_id: int
    items_found: int
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ScrapingTaskResponse(ScrapingTaskInDB):
    """Scraping task response schema"""

    pass
