from fastapi import APIRouter, Depends, status

from app.api.current_user import get_current_user
from app.api.deps import get_subscription_service
from app.domain.models.user import User
from app.schemas.subscription import SubscriptionIn, SubscriptionOut
from app.services.subscription_service import SubscriptionService

router = APIRouter()


@router.get("/", response_model=list[SubscriptionOut])
async def list_subscriptions(
    current_user: User = Depends(get_current_user),
    service: SubscriptionService = Depends(get_subscription_service),
):
    return await service.list(current_user.id)


@router.put("/", response_model=SubscriptionOut)
async def subscribe(
    body: SubscriptionIn,
    current_user: User = Depends(get_current_user),
    service: SubscriptionService = Depends(get_subscription_service),
):
    return await service.subscribe(current_user.id, body.item_id, body.partner_id, body.only_rrp)


@router.delete("/{subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(
    subscription_id: int,
    current_user: User = Depends(get_current_user),
    service: SubscriptionService = Depends(get_subscription_service),
):
    await service.unsubscribe(current_user.id, subscription_id)
