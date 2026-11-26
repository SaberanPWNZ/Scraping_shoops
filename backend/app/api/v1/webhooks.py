from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_webhook_service
from app.core.dependencies import get_current_user
from app.core.url_safety import PublicURL
from app.domain.models.user import User
from app.services.webhook_service import WebhookService

router = APIRouter()


class WebhookCreate(BaseModel):
    url: PublicURL
    secret: Optional[str] = None
    on_price_change: bool = True
    on_availability_change: bool = True


class WebhookUpdate(BaseModel):
    url: Optional[PublicURL] = None
    secret: Optional[str] = None
    is_active: Optional[bool] = None
    on_price_change: Optional[bool] = None
    on_availability_change: Optional[bool] = None


class WebhookOut(BaseModel):
    id: int
    url: str
    is_active: bool
    on_price_change: bool
    on_availability_change: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/", response_model=List[WebhookOut])
async def list_webhooks(
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(get_webhook_service),
):
    return await service.list(current_user.id)


@router.post("/", response_model=WebhookOut, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    body: WebhookCreate,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(get_webhook_service),
):
    return await service.create(
        current_user.id,
        str(body.url),
        body.secret,
        body.on_price_change,
        body.on_availability_change,
    )


@router.put("/{webhook_id}", response_model=WebhookOut)
async def update_webhook(
    webhook_id: int,
    body: WebhookUpdate,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(get_webhook_service),
):
    return await service.update(current_user.id, webhook_id, body.model_dump(exclude_unset=True))


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: int,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(get_webhook_service),
):
    await service.delete(current_user.id, webhook_id)
