from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.item import (
    ScrapingTask,
)
from app.infrastructure.repositories.base import BaseRepository


class ScrapingTaskRepository(BaseRepository[ScrapingTask]):
    def __init__(self, db: AsyncSession):
        super().__init__(ScrapingTask, db)

    async def count_completed(self) -> int:
        result = await self.db.execute(
            select(func.count()).select_from(ScrapingTask).where(ScrapingTask.status == "completed")
        )
        return result.scalar_one()

    async def recent(self, skip: int, limit: int) -> list[ScrapingTask]:
        result = await self.db.execute(
            select(ScrapingTask).order_by(ScrapingTask.created_at.desc()).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_user(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> list[ScrapingTask]:
        result = await self.db.execute(
            select(ScrapingTask)
            .where(ScrapingTask.created_by_id == user_id)
            .order_by(ScrapingTask.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
