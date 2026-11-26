from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.blocked_ip import BlockedIP
from app.infrastructure.repositories.base import BaseRepository


class BlockedIPRepository(BaseRepository[BlockedIP]):
    def __init__(self, db: AsyncSession):
        super().__init__(BlockedIP, db)

    async def get_by_ip(self, ip: str) -> Optional[BlockedIP]:
        result = await self.db.execute(select(BlockedIP).where(BlockedIP.ip_address == ip))
        return result.scalar_one_or_none()

    async def page(self, skip: int, limit: int) -> Tuple[List[BlockedIP], int]:
        total = await self.db.execute(select(func.count()).select_from(BlockedIP))
        rows = await self.db.execute(
            select(BlockedIP).order_by(BlockedIP.created_at.desc()).offset(skip).limit(limit)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def all(self) -> List[BlockedIP]:
        result = await self.db.execute(select(BlockedIP))
        return list(result.scalars().all())
