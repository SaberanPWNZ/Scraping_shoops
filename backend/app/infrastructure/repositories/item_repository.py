"""Item repository"""

from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner
from app.infrastructure.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    """Item repository with custom methods"""

    def __init__(self, db: AsyncSession):
        super().__init__(Item, db)

    async def get_by_article(self, article: str) -> Optional[Item]:
        """Get item by article"""
        result = await self.db.execute(select(Item).where(Item.article == article))
        return result.scalar_one_or_none()

    async def get_with_prices(self, item_id: int) -> Optional[Item]:
        """Get item with prices"""
        result = await self.db.execute(
            select(Item).options(selectinload(Item.prices)).where(Item.id == item_id)
        )
        return result.scalar_one_or_none()

    async def search_by_name(self, name: str, limit: int = 10) -> List[Item]:
        """Search items by name or article"""
        result = await self.db.execute(
            select(Item)
            .where(or_(Item.name.ilike(f"%{name}%"), Item.article.ilike(f"%{name}%")))
            .limit(limit)
        )
        return list(result.scalars().all())


class ItemPriceRepository(BaseRepository[ItemPrice]):
    """Item price repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(ItemPrice, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> Optional[ItemPrice]:
        """Get price by item and partner"""
        result = await self.db.execute(
            select(ItemPrice).where(
                ItemPrice.item_id == item_id, ItemPrice.partner_id == partner_id
            )
        )
        return result.scalar_one_or_none()


class ItemPartnerLinkRepository(BaseRepository[ItemPartnerLink]):
    """Item-partner link repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(ItemPartnerLink, db)

    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> List[ItemPartnerLink]:
        """Get links by item and partner"""
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
            )
        )
        return list(result.scalars().all())

    async def find(self, item_id: int, partner_id: int, url: str) -> Optional[ItemPartnerLink]:
        result = await self.db.execute(
            select(ItemPartnerLink).where(
                ItemPartnerLink.item_id == item_id,
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.partner_url == url,
            )
        )
        return result.scalar_one_or_none()

    async def active_ids_for_partner(self, partner_id: int) -> List[int]:
        result = await self.db.execute(
            select(ItemPartnerLink.id).where(
                ItemPartnerLink.partner_id == partner_id,
                ItemPartnerLink.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def active_for_partner(
        self, partner_id: int
    ) -> List[Tuple[ItemPartnerLink, Item, Optional[ItemPrice]]]:
        """Active links of a partner with their item and current price, in one query."""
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

    async def problems(self, stale_before: datetime) -> List[Tuple[ItemPartnerLink, Item, Partner]]:
        """Active links that fail or have not succeeded since stale_before."""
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


class ScrapingTaskRepository(BaseRepository[ScrapingTask]):
    """Scraping task repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(ScrapingTask, db)

    async def get_by_user(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> List[ScrapingTask]:
        """Get tasks by user"""
        result = await self.db.execute(
            select(ScrapingTask)
            .where(ScrapingTask.created_by_id == user_id)
            .order_by(ScrapingTask.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
