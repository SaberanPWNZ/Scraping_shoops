from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.url_safety import PublicURL
from app.domain.models.user import User
from app.domain.models.webhook import Webhook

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
    created_at: str

    class Config:
        from_attributes = True


@router.get("/", response_model=List[WebhookOut])
async def list_webhooks(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Webhook)
        .where(Webhook.user_id == current_user.id)
        .order_by(Webhook.created_at.desc())
    )
    return list(result.scalars().all())


@router.post("/", response_model=WebhookOut, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    body: WebhookCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    webhook = Webhook(
        user_id=current_user.id,
        url=str(body.url),
        secret=body.secret,
        on_price_change=body.on_price_change,
        on_availability_change=body.on_availability_change,
    )
    db.add(webhook)
    await db.commit()
    await db.refresh(webhook)
    return webhook


@router.put("/{webhook_id}", response_model=WebhookOut)
async def update_webhook(
    webhook_id: int,
    body: WebhookUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    webhook = await db.get(Webhook, webhook_id)
    if not webhook or webhook.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Webhook not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(webhook, field, value)
    await db.commit()
    await db.refresh(webhook)
    return webhook


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    webhook = await db.get(Webhook, webhook_id)
    if not webhook or webhook.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Webhook not found")
    await db.delete(webhook)
    await db.commit()
