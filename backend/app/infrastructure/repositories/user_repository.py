from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models.user import User
from app.infrastructure.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession):
        super().__init__(User, db)

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_telegram_id(self, telegram_id: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.telegram_id == telegram_id))
        return result.scalar_one_or_none()

    async def email_exists(self, email: str, exclude_id: Optional[int] = None) -> bool:
        query = select(User.id).where(User.email == email)
        if exclude_id:
            query = query.where(User.id != exclude_id)

        result = await self.db.execute(query)
        return result.scalar_one_or_none() is not None

    async def admin_telegram_ids(self, include_staff: bool) -> List[str]:
        role = User.is_superuser.is_(True)
        if include_staff:
            role = role | User.is_staff.is_(True)
        result = await self.db.execute(
            select(User.telegram_id).where(
                User.is_active.is_(True), User.telegram_id.isnot(None), role
            )
        )
        return [str(tid) for (tid,) in result.all() if tid]

    async def pending(self) -> List[User]:
        result = await self.db.execute(
            select(User).where(User.is_approved.is_(False)).order_by(User.created_at.asc())
        )
        return list(result.scalars().all())
