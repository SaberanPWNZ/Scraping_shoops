from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.models.item import (
    Item,
    ItemPrice,
)
from app.domain.models.partner import Partner
from app.infrastructure.repositories.base import BaseRepository


class ItemPriceRepository(BaseRepository[ItemPrice]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPrice, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> ItemPrice | None:
        result = await self.db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == item_id, ItemPrice.partner_id == partner_id
            )
        )
        return result.scalar_one_or_none()

    async def for_item(self, item_id: int) -> list[ItemPrice]:
        result = await self.db.execute(
            select(ItemPrice)
            .options(selectinload(ItemPrice.partner))
            .where(ItemPrice.item_id == item_id)
        )
        return list(result.scalars().all())

    def _rrp_comparison(self, condition, by_article: bool):
        order = (Item.article, Partner.name) if by_article else (Partner.name, Item.article)
        return (
            select(
                Item.id.label("item_id"),
                Item.article,
                Item.name,
                Item.brand,
                Item.rrp_price,
                Item.wholesale_price,
                ItemPrice.price,
                ItemPrice.is_available,
                Partner.id.label("partner_id"),
                Partner.name.label("partner_name"),
            )
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(Item.rrp_price.isnot(None), ItemPrice.is_available.is_(True), condition)
            .order_by(*order)
        )

    async def with_rrp_by_shop(self) -> list:
        result = await self.db.execute(
            select(Partner.name, ItemPrice.price, ItemPrice.is_available, Item.rrp_price)
            .join(Item, Item.id == ItemPrice.item_id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(ItemPrice.price > 0)
        )
        return [tuple(row) for row in result.all()]

    async def dumping(self, by_article: bool = False) -> list:
        query = self._rrp_comparison(ItemPrice.price < Item.rrp_price, by_article)
        return list((await self.db.execute(query)).all())

    async def above_rrp(self, by_article: bool = False) -> list:
        query = self._rrp_comparison(ItemPrice.price > Item.rrp_price, by_article)
        return list((await self.db.execute(query)).all())

    async def count_dumping(self) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(ItemPrice)
            .join(Item, Item.id == ItemPrice.item_id)
            .where(
                ItemPrice.price < Item.rrp_price,
                ItemPrice.is_available.is_(True),
                Item.rrp_price.isnot(None),
            )
        )
        return result.scalar_one()

    async def availability_mismatches(self, by_article: bool = False) -> list:
        order = (Item.article, Partner.name) if by_article else (Partner.name, Item.article)
        result = await self.db.execute(
            select(Item.article, Item.name, Item.status, Partner.name.label("partner_name"))
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                ItemPrice.is_available.is_(True),
                Item.status.notin_(["у наявності"]),
                Item.status.isnot(None),
            )
            .order_by(*order)
        )
        return list(result.all())

    async def check_bounds(self) -> tuple[datetime | None, datetime | None]:
        result = await self.db.execute(
            select(func.max(ItemPrice.last_checked), func.min(ItemPrice.last_checked))
        )
        latest, oldest = result.one()
        return latest, oldest

    async def checked_at(self, checked: datetime) -> tuple[ItemPrice, str, str] | None:
        result = await self.db.execute(
            select(ItemPrice, Item.name, Partner.name)
            .join(Item, Item.id == ItemPrice.item_id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(ItemPrice.last_checked == checked)
            .limit(1)
        )
        row = result.first()
        return tuple(row) if row else None

    async def upsert(
        self, item_id: int, partner_id: int, price: Decimal | None, is_available: bool
    ) -> None:
        """Atomic so concurrent workers never collide on the first price; None keeps the price."""
        now = datetime.now(UTC)
        changes = {"is_available": is_available, "last_checked": now}
        if price is not None:
            changes["price"] = price
        await self.db.execute(
            pg_insert(ItemPrice)
            .values(
                item_id=item_id,
                partner_id=partner_id,
                price=price if price is not None else Decimal("0"),
                is_available=is_available,
                last_checked=now,
            )
            .on_conflict_do_update(index_elements=["item_id", "partner_id"], set_=changes)
        )
