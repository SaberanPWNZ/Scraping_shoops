from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import Item
from app.domain.models.partner import Partner
from app.domain.models.subscription import Subscription
from app.domain.models.user import User
from app.infrastructure.repositories.base import BaseRepository


class SubscriptionRepository(BaseRepository[Subscription]):
    def __init__(self, db: AsyncSession):
        super().__init__(Subscription, db)

    async def for_user(self, user_id: int) -> list[tuple]:
        result = await self.db.execute(
            select(Subscription, Item.name, Partner.name, Partner.slug)
            .outerjoin(Item, Item.id == Subscription.item_id)
            .outerjoin(Partner, Partner.id == Subscription.partner_id)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.created_at.desc(), Subscription.id.desc())
        )
        return [tuple(row) for row in result.all()]

    async def find(self, user_id: int, item_id: int | None, partner_id: int | None):
        target = (
            Subscription.item_id == item_id
            if item_id is not None
            else Subscription.partner_id == partner_id
        )
        return await self.db.scalar(
            select(Subscription).where(Subscription.user_id == user_id, target)
        )

    async def recipients(self, item_id: int, partner_id: int, rrp_event: bool) -> list[str]:
        query = (
            select(User.telegram_id)
            .join(Subscription, Subscription.user_id == User.id)
            .where(
                or_(Subscription.item_id == item_id, Subscription.partner_id == partner_id),
                User.is_active.is_(True),
                User.is_approved.is_(True),
                User.telegram_id.is_not(None),
                User.telegram_id != "",
            )
            .distinct()
        )
        if not rrp_event:
            query = query.where(Subscription.only_rrp.is_(False))
        return list((await self.db.scalars(query)).all())
