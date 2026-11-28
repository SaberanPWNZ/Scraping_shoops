from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_audit_service
from app.core.dependencies import get_current_active_superuser
from app.domain.audit import AuditFilter
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("", response_model=Page[AuditLogOut])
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
    return Page[AuditLogOut](
        total=total, skip=skip, limit=limit, items=[AuditLogOut.model_validate(row) for row in rows]
    )
