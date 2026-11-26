import ipaddress
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, field_validator

from app.api.deps import get_ip_block_service
from app.core.dependencies import get_current_active_superuser
from app.services.ip_block_service import IPBlockService

router = APIRouter()


class BlockedIPCreate(BaseModel):
    ip_address: str
    reason: Optional[str] = None
    expires_at: Optional[datetime] = None

    @field_validator("ip_address")
    @classmethod
    def validate_ip(cls, v: str) -> str:
        try:
            ipaddress.ip_address(v)
        except ValueError:
            raise ValueError("Invalid IP address")
        return v


def _serialize(entry) -> dict:
    return {
        "id": entry.id,
        "ip_address": entry.ip_address,
        "reason": entry.reason,
        "blocked_by_id": entry.blocked_by_id,
        "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


@router.get("")
async def listBlockedIPs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    service: IPBlockService = Depends(get_ip_block_service),
    _admin=Depends(get_current_active_superuser),
):
    rows, total = await service.list(skip, limit)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [_serialize(row) for row in rows],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def createBlockedIP(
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
    return _serialize(entry)


@router.delete("/{ip_address}", status_code=status.HTTP_204_NO_CONTENT)
async def deleteBlockedIP(
    ip_address: str,
    service: IPBlockService = Depends(get_ip_block_service),
    _admin=Depends(get_current_active_superuser),
):
    await service.unblock(ip_address)
