from dataclasses import dataclass
from datetime import datetime

from app.domain.models.subscription import Subscription
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError


@dataclass(frozen=True)
class SubscriptionView:
    id: int
    item_id: int | None
    item_name: str | None
    partner_id: int | None
    partner_name: str | None
    partner_slug: str | None
    only_rrp: bool
    created_at: datetime


def _view(subscription: Subscription, item_name, partner_name, partner_slug) -> SubscriptionView:
    return SubscriptionView(
        id=subscription.id,
        item_id=subscription.item_id,
        item_name=item_name,
        partner_id=subscription.partner_id,
        partner_name=partner_name,
        partner_slug=partner_slug,
        only_rrp=subscription.only_rrp,
        created_at=subscription.created_at,
    )


class SubscriptionService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def list(self, user_id: int) -> list[SubscriptionView]:
        return [_view(*row) for row in await self._uow.subscriptions.for_user(user_id)]

    async def subscribe(
        self, user_id: int, item_id: int | None, partner_id: int | None, only_rrp: bool
    ) -> SubscriptionView:
        item_name = partner_name = partner_slug = None
        if item_id is not None:
            item = await self._uow.items.get_by_id(item_id)
            if not item:
                raise NotFoundError("Item not found")
            item_name = item.name
        else:
            partner = await self._uow.partners.get_by_id(partner_id)
            if not partner:
                raise NotFoundError("Partner not found")
            partner_name, partner_slug = partner.name, partner.slug
        subscription = await self._uow.subscriptions.find(user_id, item_id, partner_id)
        if subscription is None:
            subscription = self._uow.subscriptions.add(
                Subscription(user_id=user_id, item_id=item_id, partner_id=partner_id)
            )
        subscription.only_rrp = only_rrp
        await self._uow.commit()
        await self._uow.refresh(subscription)
        return _view(subscription, item_name, partner_name, partner_slug)

    async def unsubscribe(self, user_id: int, subscription_id: int) -> None:
        subscription = await self._uow.subscriptions.get_by_id(subscription_id)
        if not subscription or subscription.user_id != user_id:
            raise NotFoundError("Subscription not found")
        await self._uow.subscriptions.remove(subscription)
        await self._uow.commit()
