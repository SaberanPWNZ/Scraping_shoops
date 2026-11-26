"""Partner repository"""

from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models.partner import Partner, PartnerItem, ProductURL, ProductData
from app.infrastructure.repositories.base import BaseRepository


class PartnerRepository(BaseRepository[Partner]):
    """Partner repository with custom methods"""

    def __init__(self, db: AsyncSession):
        super().__init__(Partner, db)

    async def get_by_slug(self, slug: str) -> Optional[Partner]:
        """Get partner by slug"""
        result = await self.db.execute(select(Partner).where(Partner.slug == slug))
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[Partner]:
        """Get partner by name"""
        result = await self.db.execute(select(Partner).where(Partner.name == name))
        return result.scalar_one_or_none()

    async def list_by_name(self) -> List[Partner]:
        result = await self.db.execute(select(Partner).order_by(Partner.name))
        return list(result.scalars().all())

    async def get_active_partners(self) -> List[Partner]:
        """Get all active partners"""
        result = await self.db.execute(
            select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)
        )
        return list(result.scalars().all())


class PartnerItemRepository(BaseRepository[PartnerItem]):
    """Partner item repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(PartnerItem, db)

    async def get_by_article_and_partner(
        self, article: str, partner_id: int
    ) -> Optional[PartnerItem]:
        """Get partner item by article and partner"""
        result = await self.db.execute(
            select(PartnerItem).where(
                PartnerItem.article == article, PartnerItem.partner_id == partner_id
            )
        )
        return result.scalar_one_or_none()

    async def get_by_partner(
        self, partner_id: int, skip: int = 0, limit: int = 100
    ) -> List[PartnerItem]:
        """Get items by partner"""
        result = await self.db.execute(
            select(PartnerItem)
            .where(PartnerItem.partner_id == partner_id)
            .order_by(PartnerItem.updated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())


class ProductURLRepository(BaseRepository[ProductURL]):
    """Product URL repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(ProductURL, db)

    async def get_unprocessed(self, limit: int = 10) -> List[ProductURL]:
        """Get unprocessed URLs"""
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.is_processed.is_(False))
            .order_by(ProductURL.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_user(self, user_id: int, skip: int = 0, limit: int = 100) -> List[ProductURL]:
        """Get URLs by user"""
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.user_id == user_id)
            .order_by(ProductURL.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())


class ProductDataRepository(BaseRepository[ProductData]):
    """Product data repository"""

    def __init__(self, db: AsyncSession):
        super().__init__(ProductData, db)

    async def get_by_url(self, product_url_id: int) -> Optional[ProductData]:
        """Get product data by URL"""
        result = await self.db.execute(
            select(ProductData).where(ProductData.product_url_id == product_url_id)
        )
        return result.scalar_one_or_none()

    async def get_by_article(self, article: str) -> List[ProductData]:
        """Get product data by article"""
        result = await self.db.execute(
            select(ProductData)
            .where(ProductData.article == article)
            .order_by(ProductData.scraped_at.desc())
        )
        return list(result.scalars().all())
