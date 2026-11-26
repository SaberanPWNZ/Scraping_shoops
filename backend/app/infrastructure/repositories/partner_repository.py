from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import Item
from app.domain.models.partner import (
    Partner,
    ProductData,
    ProductURL,
    URLMatch,
)
from app.infrastructure.repositories.base import BaseRepository


class PartnerRepository(BaseRepository[Partner]):
    def __init__(self, db: AsyncSession):
        super().__init__(Partner, db)

    async def get_by_slug(self, slug: str) -> Optional[Partner]:
        result = await self.db.execute(select(Partner).where(Partner.slug == slug))
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[Partner]:
        result = await self.db.execute(select(Partner).where(Partner.name == name))
        return result.scalar_one_or_none()

    async def list_by_name(self) -> List[Partner]:
        result = await self.db.execute(select(Partner).order_by(Partner.name))
        return list(result.scalars().all())

    async def get_many(self, ids) -> dict:
        if not ids:
            return {}
        result = await self.db.execute(select(Partner).where(Partner.id.in_(ids)))
        return {p.id: p for p in result.scalars().all()}

    async def count_active(self) -> int:
        result = await self.db.execute(
            select(func.count()).select_from(Partner).where(Partner.is_active.is_(True))
        )
        return result.scalar_one()

    async def get_active_partners(self) -> List[Partner]:
        result = await self.db.execute(
            select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)
        )
        return list(result.scalars().all())


class ProductURLRepository(BaseRepository[ProductURL]):
    def __init__(self, db: AsyncSession):
        super().__init__(ProductURL, db)

    async def get_unprocessed(self, limit: int = 10) -> List[ProductURL]:
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.is_processed.is_(False))
            .order_by(ProductURL.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def with_urls(self, urls: List[str]) -> List[ProductURL]:
        result = await self.db.execute(select(ProductURL).where(ProductURL.url.in_(urls)))
        return list(result.scalars().all())

    async def confirmed_ids_and_urls(self) -> List[Tuple[int, str]]:
        result = await self.db.execute(
            select(ProductURL.id, ProductURL.url)
            .join(ProductData, ProductData.product_url_id == ProductURL.id)
            .join(URLMatch, URLMatch.product_data_id == ProductData.id)
            .where(URLMatch.is_confirmed.is_(True))
            .distinct()
        )
        return [tuple(row) for row in result.all()]

    async def find_for_user(self, user_id: int, url: str) -> Optional[ProductURL]:
        result = await self.db.execute(
            select(ProductURL).where(ProductURL.user_id == user_id, ProductURL.url == url)
        )
        return result.scalar_one_or_none()

    async def list_for_user_with_details(
        self, user_id: int
    ) -> List[Tuple[ProductURL, Optional[ProductData], Optional[Item]]]:
        confirmed_item_id = (
            select(URLMatch.item_id)
            .where(URLMatch.product_data_id == ProductData.id, URLMatch.is_confirmed.is_(True))
            .order_by(URLMatch.id)
            .limit(1)
            .correlate(ProductData)
            .scalar_subquery()
        )
        result = await self.db.execute(
            select(ProductURL, ProductData, Item)
            .outerjoin(ProductData, ProductData.product_url_id == ProductURL.id)
            .outerjoin(Item, Item.id == confirmed_item_id)
            .where(ProductURL.user_id == user_id)
            .order_by(ProductURL.created_at.desc())
        )
        return [tuple(row) for row in result.all()]

    async def get_by_user(self, user_id: int, skip: int = 0, limit: int = 100) -> List[ProductURL]:
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.user_id == user_id)
            .order_by(ProductURL.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())


class ProductDataRepository(BaseRepository[ProductData]):
    def __init__(self, db: AsyncSession):
        super().__init__(ProductData, db)

    async def get_by_url(self, product_url_id: int) -> Optional[ProductData]:
        result = await self.db.execute(
            select(ProductData).where(ProductData.product_url_id == product_url_id)
        )
        return result.scalar_one_or_none()

    async def get_by_article(self, article: str) -> List[ProductData]:
        result = await self.db.execute(
            select(ProductData)
            .where(ProductData.article == article)
            .order_by(ProductData.scraped_at.desc())
        )
        return list(result.scalars().all())


class URLMatchRepository(BaseRepository[URLMatch]):
    def __init__(self, db: AsyncSession):
        super().__init__(URLMatch, db)

    async def confirmed(self, product_data_id: int) -> List[URLMatch]:
        result = await self.db.execute(
            select(URLMatch)
            .where(URLMatch.product_data_id == product_data_id, URLMatch.is_confirmed.is_(True))
            .order_by(URLMatch.id)
        )
        return list(result.scalars().all())

    async def find(self, product_data_id: int, item_id: int) -> Optional[URLMatch]:
        result = await self.db.execute(
            select(URLMatch).where(
                URLMatch.product_data_id == product_data_id, URLMatch.item_id == item_id
            )
        )
        return result.scalar_one_or_none()
