from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.models.partner import PartnerDomain
from app.infrastructure.repositories.base import BaseRepository


class PartnerDomainRepository(BaseRepository[PartnerDomain]):
    def __init__(self, db: AsyncSession):
        super().__init__(PartnerDomain, db)

    async def list_for_partner(self, partner_id: int) -> list[PartnerDomain]:
        result = await self.db.execute(
            select(PartnerDomain)
            .where(PartnerDomain.partner_id == partner_id)
            .order_by(PartnerDomain.domain)
        )
        return list(result.scalars().all())

    async def owner_of(self, candidates: list[str]) -> PartnerDomain | None:
        if not candidates:
            return None
        result = await self.db.execute(
            select(PartnerDomain)
            .options(selectinload(PartnerDomain.partner))
            .where(PartnerDomain.domain.in_(candidates))
            .order_by(func.length(PartnerDomain.domain).desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def ensure(self, partner_id: int, domain: str) -> None:
        await self.db.execute(
            insert(PartnerDomain)
            .values(partner_id=partner_id, domain=domain)
            .on_conflict_do_nothing(index_elements=[PartnerDomain.domain])
        )
