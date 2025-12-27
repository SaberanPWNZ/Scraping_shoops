"""Partner schemas"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from decimal import Decimal
from pydantic import BaseModel, HttpUrl, Field


class PartnerBase(BaseModel):
    """Base partner schema"""
    name: str = Field(..., max_length=100)
    web_site: Optional[HttpUrl] = None
    is_active: bool = True


class PartnerCreate(PartnerBase):
    """Partner creation schema"""
    pass


class PartnerUpdate(BaseModel):
    """Partner update schema"""
    name: Optional[str] = None
    web_site: Optional[HttpUrl] = None
    is_active: Optional[bool] = None


class PartnerInDB(PartnerBase):
    """Partner in database schema"""
    id: int
    slug: str
    logo: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PartnerResponse(PartnerInDB):
    """Partner response schema"""
    pass


# PartnerItem schemas
class PartnerItemBase(BaseModel):
    """Base partner item schema"""
    article: str = Field(..., max_length=50)
    price: Optional[Decimal] = None
    status: Optional[str] = None
    availability: Optional[str] = None


class PartnerItemCreate(PartnerItemBase):
    """Partner item creation schema"""
    partner_id: int


class PartnerItemInDB(PartnerItemBase):
    """Partner item in database schema"""
    id: int
    partner_id: int
    created_at: datetime
    updated_at: datetime
    last_updated: datetime
    
    class Config:
        from_attributes = True


class PartnerItemResponse(PartnerItemInDB):
    """Partner item response schema"""
    pass


# ProductURL schemas
class ProductURLBase(BaseModel):
    """Base product URL schema"""
    url: HttpUrl
    partner: str = "unknown"


class ProductURLCreate(ProductURLBase):
    """Product URL creation schema"""
    pass


class ProductURLInDB(ProductURLBase):
    """Product URL in database schema"""
    id: int
    user_id: Optional[int] = None
    is_processed: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ProductURLResponse(ProductURLInDB):
    """Product URL response schema"""
    pass


# ProductData schemas
class ProductDataBase(BaseModel):
    """Base product data schema"""
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    price: Optional[Decimal] = None
    rrp_price: Optional[Decimal] = None
    article: Optional[str] = None
    ean: Optional[str] = None
    warranty: Optional[str] = None
    image_url: Optional[HttpUrl] = None
    availability: Optional[str] = None
    raw_data: Optional[Dict[str, Any]] = None


class ProductDataCreate(ProductDataBase):
    """Product data creation schema"""
    product_url_id: int


class ProductDataInDB(ProductDataBase):
    """Product data in database schema"""
    id: int
    product_url_id: int
    scraped_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ProductDataResponse(ProductDataInDB):
    """Product data response schema"""
    pass


# URLMatch schemas
class URLMatchBase(BaseModel):
    """Base URL match schema"""
    item_id: int
    item_name: Optional[str] = None
    confidence_level: str = "low"
    confidence_score: float = 0.0
    match_reasons: Optional[List[str]] = None
    is_confirmed: bool = False


class URLMatchCreate(URLMatchBase):
    """URL match creation schema"""
    product_data_id: int


class URLMatchInDB(URLMatchBase):
    """URL match in database schema"""
    id: int
    product_data_id: int
    confirmed_by_id: Optional[int] = None
    confirmed_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class URLMatchResponse(URLMatchInDB):
    """URL match response schema"""
    pass


# TaskLog schemas
class TaskLogBase(BaseModel):
    """Base task log schema"""
    task_type: str
    status: str = "pending"
    error_message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class TaskLogCreate(TaskLogBase):
    """Task log creation schema"""
    product_url_id: int
    celery_task_id: Optional[str] = None


class TaskLogInDB(TaskLogBase):
    """Task log in database schema"""
    id: int
    product_url_id: int
    celery_task_id: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class TaskLogResponse(TaskLogInDB):
    """Task log response schema"""
    pass


# SyncSchedule schemas
class SyncScheduleBase(BaseModel):
    """Base sync schedule schema"""
    frequency: str = "daily"
    is_active: bool = True


class SyncScheduleCreate(SyncScheduleBase):
    """Sync schedule creation schema"""
    catalog_id: int


class SyncScheduleInDB(SyncScheduleBase):
    """Sync schedule in database schema"""
    id: int
    user_id: int
    catalog_id: int
    last_synced: Optional[datetime] = None
    next_sync: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SyncScheduleResponse(SyncScheduleInDB):
    """Sync schedule response schema"""
    pass
