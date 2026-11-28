from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.partner import (
    URLMatch,
)
from app.infrastructure.repositories.base import BaseRepository


class URLMatchRepository(BaseRepository[URLMatch]):
    def __init__(self, db: AsyncSession):
        super().__init__(URLMatch, db)

    async def confirmed(self, product_data_id: int) -> list[URLMatch]:
        result = await self.db.execute(
            select(URLMatch)
            .where(URLMatch.product_data_id == product_data_id, URLMatch.is_confirmed.is_(True))
            .order_by(URLMatch.id)
        )
        return list(result.scalars().all())

    async def find(self, product_data_id: int, item_id: int) -> URLMatch | None:
        result = await self.db.execute(
            select(URLMatch).where(
                URLMatch.product_data_id == product_data_id, URLMatch.item_id == item_id
            )
        )
        return result.scalar_one_or_none()
