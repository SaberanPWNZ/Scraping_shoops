from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.link_health import PARSE_FAILURE
from app.domain.models.item import (
    Item,
    ItemPartnerLink,
    ItemPrice,
)
from app.domain.models.partner import Partner
from app.infrastructure.repositories.base import BaseRepository


class ItemPartnerLinkRepository(BaseRepository[ItemPartnerLink]):
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPartnerLink, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> list[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
            )
        )
        return list(result.scalars().all())

    async def find(self, item_id: int, partner_id: int, url: str) -> ItemPartnerLink | None:
        result = await self.db.execute(
            select(ItemPartnerLink)
            .where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.partner_url == url,
            )
            .order_by(ItemPartnerLink.id)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def find_by_article(
        self, item_id: int, partner_id: int, article: str
    ) -> ItemPartnerLink | None:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.partner_article == article,
            )
        )
        return result.scalar_one_or_none()

    async def active_ids(self, item_ids: list[int] | None = None) -> list[int]:
        query = select(ItemPartnerLink.id).where(ItemPartnerLink.is_active.is_(True))
        if item_ids is not None:
            query = query.where(ItemPartnerLink.item_id.in_(item_ids))
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def count_active(self) -> int:
        result = await self.db.execute(
            select(func.count(ItemPartnerLink.id)).where(ItemPartnerLink.is_active.is_(True))
        )
        return result.scalar() or 0

    async def active_ids_and_urls(self) -> list[tuple[int, str]]:
        result = await self.db.execute(
            select(ItemPartnerLink.id, ItemPartnerLink.partner_url).where(
                ItemPartnerLink.is_active.is_(True)
            )
        )
        return [tuple(row) for row in result.all()]

    async def due_ids_and_urls(
        self, changed_since: datetime, attempted_before: datetime
    ) -> list[tuple[int, str]]:
        below_rrp = (
            select(ItemPrice.id)
            .join(Item, Item.id == ItemPrice.item_id)
            .where(
                ItemPrice.item_id == ItemPartnerLink.item_id,
                ItemPrice.partner_id == ItemPartnerLink.partner_id,
                ItemPrice.is_available.is_(True),
                ItemPrice.price < Item.rrp_price,
            )
            .exists()
        )
        result = await self.db.execute(
            select(ItemPartnerLink.id, ItemPartnerLink.partner_url).where(
                ItemPartnerLink.is_active.is_(True),
                or_(
                    ItemPartnerLink.last_attempt_at.is_(None),
                    ItemPartnerLink.last_attempt_at <= attempted_before,
                    ItemPartnerLink.consecutive_failures > 0,
                    ItemPartnerLink.last_change_at.is_(None),
                    ItemPartnerLink.last_change_at >= changed_since,
                    below_rrp,
                ),
            )
        )
        return [tuple(row) for row in result.all()]

    async def active_with_partner_name(self) -> list[tuple[ItemPartnerLink, str]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Partner.name)
            .join(Partner, Partner.id == ItemPartnerLink.partner_id)
            .where(ItemPartnerLink.is_active.is_(True))
        )
        return [tuple(row) for row in result.all()]

    async def first_active_with_url(self, url: str) -> ItemPartnerLink | None:
        result = await self.db.execute(
            select(ItemPartnerLink)
            .where(ItemPartnerLink.partner_url == url, ItemPartnerLink.is_active.is_(True))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def first_active_url(self, item_id: int, partner_id: int) -> str | None:
        result = await self.db.execute(
            select(ItemPartnerLink.partner_url)
            .where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
            .limit(1)
        )
        return result.scalar()

    async def active_for_item(self, item_id: int) -> list[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def with_url(self, url: str) -> list[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(ItemPartnerLink.partner_url == url)
        )
        return list(result.scalars().all())

    async def upsert_active(self, item_id: int, partner_id: int, article: str, url: str) -> int:
        stmt = (
            pg_insert(ItemPartnerLink)
            .values(
                item_id=item_id,
                partner_id=partner_id,
                partner_article=article,
                partner_url=url,
                is_active=True,
            )
            .on_conflict_do_update(
                index_elements=["item_id", "partner_id", "partner_article"],
                set_={"partner_url": url, "is_active": True},
            )
            .returning(ItemPartnerLink.id)
        )
        return (await self.db.execute(stmt)).scalar_one()

    async def active_ids_for_partner(self, partner_id: int) -> list[int]:
        result = await self.db.execute(
            select(ItemPartnerLink.id).where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def active_for_partner(
        self, partner_id: int
    ) -> list[tuple[ItemPartnerLink, Item, ItemPrice | None]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Item, ItemPrice)
            .join(Item, Item.id == ItemPartnerLink.item_id)
            .outerjoin(
                ItemPrice,
                and_(
                    ItemPrice.item_id == ItemPartnerLink.item_id,
                    ItemPrice.partner_id == ItemPartnerLink.partner_id,
                ),
            )
            .where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
            .order_by(ItemPartnerLink.created_at.desc())
        )
        return [tuple(row) for row in result.all()]

    async def problems(self, stale_before: datetime) -> list[tuple[ItemPartnerLink, Item, Partner]]:
        result = await self.db.execute(
            select(ItemPartnerLink, Item, Partner)
            .join(Item, Item.id == ItemPartnerLink.item_id)
            .join(Partner, Partner.id == ItemPartnerLink.partner_id)
            .where(
                ItemPartnerLink.is_active.is_(True),
                ItemPartnerLink.last_attempt_at.isnot(None),
                or_(
                    ItemPartnerLink.consecutive_failures > 0,
                    ItemPartnerLink.last_success_at.is_(None),
                    ItemPartnerLink.last_success_at < stale_before,
                ),
            )
            .order_by(
                ItemPartnerLink.consecutive_failures.desc(),
                ItemPartnerLink.last_success_at.asc().nulls_first(),
            )
        )
        return [tuple(row) for row in result.all()]

    async def parser_health(self, partner_id: int) -> tuple[int, int]:
        broken = and_(
            ItemPartnerLink.consecutive_failures > 0,
            ItemPartnerLink.last_failure_kind == PARSE_FAILURE,
        )
        result = await self.db.execute(
            select(func.count(), func.count().filter(broken)).where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        total, failing = result.one()
        return total, failing
