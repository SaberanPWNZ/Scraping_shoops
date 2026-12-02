from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.domain.models.partner import Partner
from app.domain.models.scrape_sample import ScrapeSample
from app.infrastructure.repositories.base import BaseRepository


class ScrapeSampleRepository(BaseRepository[ScrapeSample]):
    def __init__(self, db: AsyncSession):
        super().__init__(ScrapeSample, db)

    async def latest_at(self, partner_id: int) -> datetime | None:
        result = await self.db.execute(
            select(func.max(ScrapeSample.created_at)).where(ScrapeSample.partner_id == partner_id)
        )
        return result.scalar_one_or_none()

    async def prune(self, partner_id: int, keep: int) -> None:
        kept = (
            select(ScrapeSample.id)
            .where(ScrapeSample.partner_id == partner_id)
            .order_by(ScrapeSample.created_at.desc(), ScrapeSample.id.desc())
            .limit(keep)
        )
        await self.db.execute(
            delete(ScrapeSample).where(
                ScrapeSample.partner_id == partner_id, ScrapeSample.id.not_in(kept)
            )
        )

    async def list_recent(self) -> list[tuple[ScrapeSample, Partner]]:
        result = await self.db.execute(
            select(ScrapeSample, Partner)
            .options(defer(ScrapeSample.page_gz))
            .join(Partner, Partner.id == ScrapeSample.partner_id)
            .order_by(ScrapeSample.created_at.desc(), ScrapeSample.id.desc())
        )
        return [tuple(row) for row in result.all()]
