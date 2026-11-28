from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.partner import (
    Partner,
)
from app.infrastructure.repositories.base import BaseRepository


class PartnerRepository(BaseRepository[Partner]):
    def __init__(self, db: AsyncSession):
        super().__init__(Partner, db)

    async def get_by_slug(self, slug: str) -> Partner | None:
        result = await self.db.execute(select(Partner).where(Partner.slug == slug))
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Partner | None:
        result = await self.db.execute(select(Partner).where(Partner.name == name))
        return result.scalar_one_or_none()

    async def list_by_name(self) -> list[Partner]:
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

    async def get_active_partners(self) -> list[Partner]:
        result = await self.db.execute(
            select(Partner).where(Partner.is_active.is_(True)).order_by(Partner.name)
        )
        return list(result.scalars().all())
