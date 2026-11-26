from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_tracking_service
from app.core.dependencies import get_current_staff_user, get_current_user
from app.core.url_safety import PublicURL
from app.domain.models.user import User
from app.services.tracking_service import TrackedUrl, TrackingService

router = APIRouter()


class ProductDataOut(BaseModel):
    id: int
    title: str
    price: Optional[float] = None
    rrp_price: Optional[float] = None
    article: Optional[str] = None
    ean: Optional[str] = None
    availability: Optional[str] = None
    image_url: Optional[str] = None
    scraped_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LinkedItemOut(BaseModel):
    id: int
    name: str
    article: Optional[str] = None


class TrackedURLOut(BaseModel):
    id: int
    url: str
    partner: str
    is_processed: bool
    scraped_data: Optional[ProductDataOut] = None
    linked_item: Optional[LinkedItemOut] = None
    created_at: datetime


class AddURLIn(BaseModel):
    url: PublicURL


class LinkItemIn(BaseModel):
    item_id: int


def _out(tracked: TrackedUrl) -> TrackedURLOut:
    url, data, item = tracked.url, tracked.data, tracked.item
    return TrackedURLOut(
        id=url.id,
        url=url.url,
        partner=url.partner,
        is_processed=url.is_processed,
        scraped_data=ProductDataOut.model_validate(data) if data else None,
        linked_item=LinkedItemOut(id=item.id, name=item.name, article=item.article)
        if item
        else None,
        created_at=url.created_at,
    )


@router.get("/urls", response_model=List[TrackedURLOut])
async def list_tracked_urls(
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return [_out(t) for t in await service.list(current_user.id)]


@router.post("/urls", response_model=TrackedURLOut, status_code=status.HTTP_201_CREATED)
async def add_tracked_url(
    body: AddURLIn,
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return _out(await service.add(current_user.id, body.url))


@router.delete("/urls/{url_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_tracked_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    await service.remove(current_user.id, url_id)


@router.post("/urls/{url_id}/link", response_model=TrackedURLOut)
async def link_url_to_item(
    url_id: int,
    body: LinkItemIn,
    current_user: User = Depends(get_current_staff_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return _out(await service.link(current_user.id, url_id, body.item_id))


@router.delete("/urls/{url_id}/link", response_model=TrackedURLOut)
async def unlink_url_from_item(
    url_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return _out(await service.unlink(current_user.id, url_id))


@router.post("/urls/{url_id}/refresh", response_model=TrackedURLOut)
async def refresh_tracked_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return _out(await service.refresh(current_user.id, url_id))
