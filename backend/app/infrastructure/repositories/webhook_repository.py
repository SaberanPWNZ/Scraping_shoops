from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.webhook import Webhook
from app.infrastructure.repositories.base import BaseRepository

_EVENT_FLAGS = {
    "price_change": Webhook.on_price_change,
    "availability_change": Webhook.on_availability_change,
}


class WebhookRepository(BaseRepository[Webhook]):
    def __init__(self, db: AsyncSession):
        super().__init__(Webhook, db)

    async def for_user(self, user_id: int) -> List[Webhook]:
        result = await self.db.execute(
            select(Webhook).where(Webhook.user_id == user_id).order_by(Webhook.created_at.desc())
        )
        return list(result.scalars().all())

    async def subscribed_to(self, event_type: str) -> List[Webhook]:
        flag = _EVENT_FLAGS.get(event_type)
        if flag is None:
            return []
        result = await self.db.execute(
            select(Webhook).where(Webhook.is_active.is_(True), flag.is_(True))
        )
        return list(result.scalars().all())
