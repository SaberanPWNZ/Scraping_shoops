from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.catalog import CatalogSource
from app.domain.models.item import Item
from app.infrastructure.repositories.base import BaseRepository


class CatalogSourceRepository(BaseRepository[CatalogSource]):
    def __init__(self, db: AsyncSession):
        super().__init__(CatalogSource, db)

    async def list_ordered(self, active_only: bool = False) -> list[CatalogSource]:
        query = select(CatalogSource).order_by(CatalogSource.name, CatalogSource.id)
        if active_only:
            query = query.where(CatalogSource.is_active.is_(True))
        return list((await self.db.execute(query)).scalars().all())

    async def items_of(self, source_id: int) -> list[Item]:
        result = await self.db.execute(select(Item).where(Item.catalog_source_id == source_id))
        return list(result.scalars().all())

    async def ever_created(self) -> bool:
        sequence = await self.db.scalar(
            text("SELECT pg_get_serial_sequence('catalog_source', 'id')")
        )
        return bool(await self.db.scalar(text(f"SELECT is_called FROM {sequence}")))
