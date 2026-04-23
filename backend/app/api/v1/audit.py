from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_superuser
from app.domain.models.audit_log import AuditLog

router = APIRouter()


@router.get("")
async def listAuditLogs(
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    date_from: Optional[datetime] = Query(None, alias="from"),
    date_to: Optional[datetime] = Query(None, alias="to"),
    q: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(get_current_active_superuser),
):
    base = select(AuditLog)
    if user_id is not None:
        base = base.where(AuditLog.user_id == user_id)
    if action:
        base = base.where(AuditLog.action == action)
    if resource_type:
        base = base.where(AuditLog.resource_type == resource_type)
    if date_from:
        base = base.where(AuditLog.created_at >= date_from)
    if date_to:
        base = base.where(AuditLog.created_at <= date_to)
    if q:
        like = f"%{q}%"
        base = base.where(
            or_(
                AuditLog.path.ilike(like),
                AuditLog.user_email.ilike(like),
                AuditLog.action.ilike(like),
            )
        )

    total_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = int(total_result.scalar() or 0)

    rows_result = await db.execute(
        base.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
    )
    items = rows_result.scalars().all()

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "user_email": row.user_email,
                "method": row.method,
                "path": row.path,
                "status_code": row.status_code,
                "action": row.action,
                "resource_type": row.resource_type,
                "resource_id": row.resource_id,
                "payload": row.payload,
                "query": row.query,
                "ip_address": row.ip_address,
                "user_agent": row.user_agent,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in items
        ],
    }
