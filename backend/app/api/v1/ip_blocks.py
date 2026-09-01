import ipaddress
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_superuser
from app.services import ip_block_service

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
    db: AsyncSession = Depends(get_db),
    _admin=Depends(get_current_active_superuser),
):
    rows, total = await ip_block_service.list_blocked(db, skip, limit)
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [_serialize(row) for row in rows],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def createBlockedIP(
    payload: BlockedIPCreate,
    db: AsyncSession = Depends(get_db),
    admin=Depends(get_current_active_superuser),
):
    entry = await ip_block_service.block_ip(
        db,
        ip=payload.ip_address,
        reason=payload.reason,
        blocked_by_id=admin.id,
        expires_at=payload.expires_at,
    )
    return _serialize(entry)


@router.delete("/{ip_address}", status_code=status.HTTP_204_NO_CONTENT)
async def deleteBlockedIP(
    ip_address: str,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(get_current_active_superuser),
):
    removed = await ip_block_service.unblock_ip(db, ip_address)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="IP не знайдено")
