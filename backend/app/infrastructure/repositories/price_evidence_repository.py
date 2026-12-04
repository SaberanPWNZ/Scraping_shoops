from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.price_evidence import PriceEvidence
from app.infrastructure.repositories.base import BaseRepository


class PriceEvidenceRepository(BaseRepository[PriceEvidence]):
    def __init__(self, db: AsyncSession):
        super().__init__(PriceEvidence, db)

    async def latest_price(self, item_id: int, partner_id: int):
        return await self.db.scalar(
            select(PriceEvidence.price)
            .where(PriceEvidence.item_id == item_id, PriceEvidence.partner_id == partner_id)
            .order_by(PriceEvidence.captured_at.desc(), PriceEvidence.id.desc())
            .limit(1)
        )

    async def for_partner(self, partner_id: int, since: datetime) -> list[tuple]:
        result = await self.db.execute(
            select(PriceEvidence.id, PriceEvidence.item_id, PriceEvidence.captured_at)
            .where(PriceEvidence.partner_id == partner_id, PriceEvidence.captured_at >= since)
            .order_by(PriceEvidence.item_id, PriceEvidence.captured_at, PriceEvidence.id)
        )
        return [tuple(row) for row in result.all()]

    async def purge_before(self, cutoff: datetime) -> int:
        result = await self.db.execute(
            delete(PriceEvidence).where(PriceEvidence.captured_at < cutoff)
        )
        return result.rowcount or 0
