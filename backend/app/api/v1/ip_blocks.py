from fastapi import APIRouter, Depends, Query, status

from app.api.current_user import get_current_active_superuser
from app.api.deps import get_ip_block_service
from app.schemas.common import Page
from app.schemas.ip_block import BlockedIPCreate, BlockedIPOut
from app.services.ip_block_service import IPBlockService

router = APIRouter()


@router.get("", response_model=Page[BlockedIPOut])
async def list_blocked_ips(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    service: IPBlockService = Depends(get_ip_block_service),
    _admin=Depends(get_current_active_superuser),
):
    rows, total = await service.list(skip, limit)
    return Page[BlockedIPOut](
        total=total,
        skip=skip,
        limit=limit,
        items=[BlockedIPOut.model_validate(row) for row in rows],
    )


@router.post("", response_model=BlockedIPOut, status_code=status.HTTP_201_CREATED)
async def create_blocked_ip(
    payload: BlockedIPCreate,
    service: IPBlockService = Depends(get_ip_block_service),
    admin=Depends(get_current_active_superuser),
):
    entry = await service.block(
        ip=payload.ip_address,
        reason=payload.reason,
        blocked_by_id=admin.id,
        expires_at=payload.expires_at,
    )
    return BlockedIPOut.model_validate(entry)


@router.delete("/{ip_address}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blocked_ip(
    ip_address: str,
    service: IPBlockService = Depends(get_ip_block_service),
    _admin=Depends(get_current_active_superuser),
):
    await service.unblock(ip_address)
