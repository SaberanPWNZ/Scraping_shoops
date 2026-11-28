from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import Item
from app.domain.models.partner import (
    ProductData,
    ProductURL,
    URLMatch,
)
from app.infrastructure.repositories.base import BaseRepository


class ProductURLRepository(BaseRepository[ProductURL]):
    def __init__(self, db: AsyncSession):
        super().__init__(ProductURL, db)

    async def get_unprocessed(self, limit: int = 10) -> list[ProductURL]:
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.is_processed.is_(False))
            .order_by(ProductURL.created_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def with_urls(self, urls: list[str]) -> list[ProductURL]:
        result = await self.db.execute(select(ProductURL).where(ProductURL.url.in_(urls)))
        return list(result.scalars().all())

    async def confirmed_ids_and_urls(self) -> list[tuple[int, str]]:
        result = await self.db.execute(
            select(ProductURL.id, ProductURL.url)
            .join(ProductData, ProductData.product_url_id == ProductURL.id)
            .join(URLMatch, URLMatch.product_data_id == ProductData.id)
            .where(URLMatch.is_confirmed.is_(True))
            .distinct()
        )
        return [tuple(row) for row in result.all()]

    async def find_for_user(self, user_id: int, url: str) -> ProductURL | None:
        result = await self.db.execute(
            select(ProductURL).where(ProductURL.user_id == user_id, ProductURL.url == url)
        )
        return result.scalar_one_or_none()

    async def list_for_user_with_details(
        self, user_id: int
    ) -> list[tuple[ProductURL, ProductData | None, Item | None]]:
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

    async def get_by_user(self, user_id: int, skip: int = 0, limit: int = 100) -> list[ProductURL]:
        result = await self.db.execute(
            select(ProductURL)
            .where(ProductURL.user_id == user_id)
            .order_by(ProductURL.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
