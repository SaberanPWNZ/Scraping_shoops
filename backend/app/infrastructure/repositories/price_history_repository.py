from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import (
    ItemPriceHistory,
)
from app.domain.models.partner import Partner
from app.infrastructure.repositories.base import BaseRepository


class ItemPriceHistoryRepository(BaseRepository[ItemPriceHistory]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPriceHistory, db)

    async def since(self, item_id: int, since: datetime) -> list[tuple[ItemPriceHistory, str]]:
        result = await self.db.execute(
            select(ItemPriceHistory, Partner.name)
            .join(Partner, ItemPriceHistory.partner_id == Partner.id)
            .where(ItemPriceHistory.item_id == item_id, ItemPriceHistory.recorded_at >= since)
            .order_by(ItemPriceHistory.recorded_at)
        )
        return [tuple(row) for row in result.all()]

    async def per_partner(self, item_id: int, since: datetime, aggregate) -> dict:
        result = await self.db.execute(
            select(ItemPriceHistory.partner_id, Partner.name, aggregate(ItemPriceHistory.price))
            .join(Partner, ItemPriceHistory.partner_id == Partner.id)
            .where(ItemPriceHistory.item_id == item_id, ItemPriceHistory.recorded_at >= since)
            .group_by(ItemPriceHistory.partner_id, Partner.name)
        )
        return {pid: (name, float(value)) for pid, name, value in result.all()}

    async def min_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.min)

    async def avg_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.avg)
