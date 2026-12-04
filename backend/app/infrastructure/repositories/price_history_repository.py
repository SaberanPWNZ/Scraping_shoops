from datetime import datetime

from sqlalchemy import and_, delete, distinct, func, select, union_all
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import ItemPriceHistory, ItemRrpHistory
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

    async def latest_before(
        self, item_id: int, before: datetime
    ) -> list[tuple[ItemPriceHistory, str]]:
        result = await self.db.execute(
            select(ItemPriceHistory, Partner.name)
            .join(Partner, ItemPriceHistory.partner_id == Partner.id)
            .where(ItemPriceHistory.item_id == item_id, ItemPriceHistory.recorded_at < before)
            .ext(distinct_on(ItemPriceHistory.partner_id))
            .order_by(ItemPriceHistory.partner_id, ItemPriceHistory.recorded_at.desc())
        )
        return [tuple(row) for row in result.all()]

    async def weekly_rrp_breaches(self, partner_id: int, since: datetime) -> list[tuple]:
        history = ItemPriceHistory
        week = func.date_trunc("week", history.recorded_at).label("week")
        rrp_then = (
            select(ItemRrpHistory.rrp_price)
            .where(
                ItemRrpHistory.item_id == history.item_id,
                ItemRrpHistory.valid_from <= history.recorded_at,
            )
            .order_by(ItemRrpHistory.valid_from.desc(), ItemRrpHistory.id.desc())
            .limit(1)
            .correlate(history)
            .scalar_subquery()
        )
        observed = history.is_available.is_(True)
        below = and_(observed, history.price < rrp_then)
        result = await self.db.execute(
            select(
                week,
                func.count(distinct(history.item_id)).filter(observed),
                func.count(distinct(history.item_id)).filter(below),
            )
            .where(history.partner_id == partner_id, history.recorded_at >= since)
            .group_by(week)
            .order_by(week)
        )
        return [tuple(row) for row in result.all()]

    async def partner_timeline(self, partner_id: int, since: datetime) -> list[tuple]:
        history = ItemPriceHistory
        columns = (history.item_id, history.price, history.is_available, history.recorded_at)
        in_period = select(*columns).where(
            history.partner_id == partner_id, history.recorded_at >= since
        )
        in_force = (
            select(*columns)
            .where(history.partner_id == partner_id, history.recorded_at < since)
            .ext(distinct_on(history.item_id))
            .order_by(history.item_id, history.recorded_at.desc())
            .subquery()
        )
        rows = union_all(in_period, select(in_force)).subquery()
        result = await self.db.execute(select(rows).order_by(rows.c.item_id, rows.c.recorded_at))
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
