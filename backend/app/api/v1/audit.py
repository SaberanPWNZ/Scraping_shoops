from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_audit_service
from app.core.dependencies import get_current_active_superuser
from app.infrastructure.repositories.audit_repository import AuditFilter
from app.services.audit_service import AuditService

router = APIRouter()


def _serialize(row) -> dict:
    return {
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


@router.get("")
async def list_audit_logs(
    user_id: int | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    q: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    service: AuditService = Depends(get_audit_service),
    _admin=Depends(get_current_active_superuser),
):
    filters = AuditFilter(user_id, action, resource_type, date_from, date_to, q)
    rows, total = await service.search(filters, skip, limit)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [_serialize(row) for row in rows],
    }
