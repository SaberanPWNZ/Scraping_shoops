from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.partner import (
    ProductData,
)
from app.infrastructure.repositories.base import BaseRepository


class ProductDataRepository(BaseRepository[ProductData]):
    def __init__(self, db: AsyncSession):
        super().__init__(ProductData, db)

    async def get_by_url(self, product_url_id: int) -> ProductData | None:
        result = await self.db.execute(
            select(ProductData).where(ProductData.product_url_id == product_url_id)
        )
        return result.scalar_one_or_none()

    async def get_by_article(self, article: str) -> list[ProductData]:
        result = await self.db.execute(
            select(ProductData)
            .where(ProductData.article == article)
            .order_by(ProductData.scraped_at.desc())
        )
        return list(result.scalars().all())
