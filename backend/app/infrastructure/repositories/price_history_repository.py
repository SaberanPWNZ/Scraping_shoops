from datetime import datetime

from sqlalchemy import delete, func, select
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

    async def last_recorded_at(self, item_id: int, partner_id: int) -> datetime | None:
        return await self.db.scalar(
            select(func.max(ItemPriceHistory.recorded_at)).where(
                ItemPriceHistory.item_id == item_id,
                ItemPriceHistory.partner_id == partner_id,
            )
        )

    async def purge_before(self, cutoff: datetime) -> int:
        result = await self.db.execute(
            delete(ItemPriceHistory).where(ItemPriceHistory.recorded_at < cutoff)
        )
        return result.rowcount or 0

    async def compact(self) -> int:
        pair = (ItemPriceHistory.item_id, ItemPriceHistory.partner_id)
        ordered = ItemPriceHistory.recorded_at
        ranked = select(
            ItemPriceHistory.id,
            ItemPriceHistory.price,
            ItemPriceHistory.is_available,
            func.lag(ItemPriceHistory.price)
            .over(partition_by=pair, order_by=ordered)
            .label("prev_price"),
            func.lag(ItemPriceHistory.is_available)
            .over(partition_by=pair, order_by=ordered)
            .label("prev_available"),
            func.row_number()
            .over(partition_by=(*pair, func.date_trunc("day", ordered)), order_by=ordered)
            .label("nth_in_day"),
        ).subquery()
        redundant = select(ranked.c.id).where(
            ranked.c.prev_price.is_not_distinct_from(ranked.c.price),
            ranked.c.prev_available.is_not_distinct_from(ranked.c.is_available),
            ranked.c.nth_in_day > 1,
        )
        result = await self.db.execute(
            delete(ItemPriceHistory).where(ItemPriceHistory.id.in_(redundant))
        )
        return result.rowcount or 0

    async def min_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.min)

    async def avg_per_partner(self, item_id: int, since: datetime) -> dict:
        return await self.per_partner(item_id, since, func.avg)
