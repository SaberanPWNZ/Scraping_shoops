from fastapi import APIRouter, Depends, status

from app.api.deps import get_webhook_service
from app.core.dependencies import get_current_user
from app.domain.models.user import User
from app.schemas.webhook import WebhookCreate, WebhookOut, WebhookUpdate
from app.services.webhook_service import WebhookService

router = APIRouter()


@router.get("/", response_model=list[WebhookOut])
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
