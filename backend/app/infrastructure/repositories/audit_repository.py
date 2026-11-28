from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.audit_log import AuditLog
from app.infrastructure.repositories.base import BaseRepository


@dataclass(frozen=True)
class AuditFilter:
    user_id: int | None = None
    action: str | None = None
    resource_type: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    q: str | None = None


class AuditLogRepository(BaseRepository[AuditLog]):
    def __init__(self, db: AsyncSession):
        super().__init__(AuditLog, db)

    async def search(self, f: AuditFilter, skip: int, limit: int) -> tuple[list[AuditLog], int]:
        base = select(AuditLog)
        if f.user_id is not None:
            base = base.where(AuditLog.user_id == f.user_id)
        if f.action:
            base = base.where(AuditLog.action == f.action)
        if f.resource_type:
            base = base.where(AuditLog.resource_type == f.resource_type)
        if f.date_from:
            base = base.where(AuditLog.created_at >= f.date_from)
        if f.date_to:
            base = base.where(AuditLog.created_at <= f.date_to)
        if f.q:
            like = f"%{f.q}%"
            base = base.where(
                or_(
                    AuditLog.path.ilike(like),
                    AuditLog.user_email.ilike(like),
                    AuditLog.action.ilike(like),
                )
            )

        total = await self.db.execute(select(func.count()).select_from(base.subquery()))
        rows = await self.db.execute(
            base.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
        )
        return list(rows.scalars().all()), int(total.scalar() or 0)
