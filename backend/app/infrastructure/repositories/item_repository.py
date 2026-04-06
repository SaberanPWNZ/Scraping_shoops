"""Item repository"""
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.domain.models.item import Item, ItemPrice, ItemPartnerLink, ScrapingTask
from app.infrastructure.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    """Item repository with custom methods"""
    
    def __init__(self, db: AsyncSession):
        super().__init__(Item, db)
    
    async def get_by_article(self, article: str) -> Optional[Item]:
        """Get item by article"""
        result = await self.db.execute(
            select(Item).where(Item.article == article)
        )
        return result.scalar_one_or_none()
    
    async def get_with_prices(self, item_id: int) -> Optional[Item]:
        """Get item with prices"""
        result = await self.db.execute(
            select(Item)
            .options(selectinload(Item.prices))
            .where(Item.id == item_id)
        )
        return result.scalar_one_or_none()
    
    async def search_by_name(self, name: str, limit: int = 10) -> List[Item]:
        """Search items by name or article"""
        from sqlalchemy import or_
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
            select(ItemPrice)
            .where(ItemPrice.item_id == item_id, ItemPrice.partner_id == partner_id)
        )
        return result.scalar_one_or_none()


class ItemPartnerLinkRepository(BaseRepository[ItemPartnerLink]):
    """Item-partner link repository"""
    
    def __init__(self, db: AsyncSession):
        super().__init__(ItemPartnerLink, db)
    
    async def get_by_item_and_partner(self, item_id: int, partner_id: int) -> List[ItemPartnerLink]:
        """Get links by item and partner"""
        result = await self.db.execute(
            select(ItemPartnerLink)
            .where(ItemPartnerLink.item_id == item_id, ItemPartnerLink.partner_id == partner_id)
        )
        return list(result.scalars().all())


class ScrapingTaskRepository(BaseRepository[ScrapingTask]):
    """Scraping task repository"""
    
    def __init__(self, db: AsyncSession):
        super().__init__(ScrapingTask, db)
    
    async def get_by_user(self, user_id: int, skip: int = 0, limit: int = 100) -> List[ScrapingTask]:
        """Get tasks by user"""
        result = await self.db.execute(
            select(ScrapingTask)
            .where(ScrapingTask.created_by_id == user_id)
            .order_by(ScrapingTask.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
