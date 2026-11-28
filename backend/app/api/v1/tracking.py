from fastapi import APIRouter, Depends, status

from app.api.deps import get_tracking_service
from app.core.dependencies import get_current_staff_user, get_current_user
from app.domain.models.user import User
from app.schemas.tracking import AddURLIn, LinkItemIn, TrackedURLOut
from app.services.tracking_service import TrackingService

router = APIRouter()


@router.get("/urls", response_model=list[TrackedURLOut])
async def list_tracked_urls(
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return [TrackedURLOut.from_tracked(t) for t in await service.list(current_user.id)]


@router.post("/urls", response_model=TrackedURLOut, status_code=status.HTTP_201_CREATED)
async def add_tracked_url(
    body: AddURLIn,
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return TrackedURLOut.from_tracked(await service.add(current_user.id, body.url))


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
    return TrackedURLOut.from_tracked(await service.link(current_user.id, url_id, body.item_id))


@router.delete("/urls/{url_id}/link", response_model=TrackedURLOut)
async def unlink_url_from_item(
    url_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return TrackedURLOut.from_tracked(await service.unlink(current_user.id, url_id))


@router.post("/urls/{url_id}/refresh", response_model=TrackedURLOut)
async def refresh_tracked_url(
    url_id: int,
    current_user: User = Depends(get_current_user),
    service: TrackingService = Depends(get_tracking_service),
):
    return TrackedURLOut.from_tracked(await service.refresh(current_user.id, url_id))
