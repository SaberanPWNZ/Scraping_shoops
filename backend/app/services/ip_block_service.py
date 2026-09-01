import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.domain.models.blocked_ip import BlockedIP

logger = logging.getLogger(__name__)

REDIS_KEY_PREFIX = "ipblock:"

_redis_client = None


def _client():
    global _redis_client
    if _redis_client is None:
        _redis_client = get_redis(socket_timeout=1)
    return _redis_client


async def is_blocked(ip: str) -> bool:
    try:
        return bool(await asyncio.to_thread(_client().exists, REDIS_KEY_PREFIX + ip))
    except Exception as exc:
        logger.warning("ip_block_service: redis check failed: %s", exc)
        return False


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _ttl_seconds(expires_at: Optional[datetime]) -> Optional[int]:
    if expires_at is None:
        return None
    now = datetime.now(timezone.utc)
    remaining = (_as_utc(expires_at) - now).total_seconds()
    return max(1, int(remaining))


async def _cache_block(ip: str, expires_at: Optional[datetime]) -> None:
    key = REDIS_KEY_PREFIX + ip
    ttl = _ttl_seconds(expires_at)

    def _set():
        client = _client()
        if ttl is None:
            client.set(key, "1")
        else:
            client.set(key, "1", ex=ttl)

    try:
        await asyncio.to_thread(_set)
    except Exception as exc:
        logger.warning("ip_block_service: redis set failed: %s", exc)


async def _uncache_block(ip: str) -> None:
    try:
        await asyncio.to_thread(_client().delete, REDIS_KEY_PREFIX + ip)
    except Exception as exc:
        logger.warning("ip_block_service: redis delete failed: %s", exc)


async def block_ip(
    db: AsyncSession,
    ip: str,
    reason: Optional[str],
    blocked_by_id: Optional[int],
    expires_at: Optional[datetime],
) -> BlockedIP:
    existing = (
        await db.execute(select(BlockedIP).where(BlockedIP.ip_address == ip))
    ).scalar_one_or_none()

    if existing:
        existing.reason = reason
        existing.blocked_by_id = blocked_by_id
        existing.expires_at = expires_at
        entry = existing
    else:
        entry = BlockedIP(
            ip_address=ip,
            reason=reason,
            blocked_by_id=blocked_by_id,
            expires_at=expires_at,
        )
        db.add(entry)

    await db.flush()
    await db.refresh(entry)
    await _cache_block(ip, expires_at)
    return entry


async def unblock_ip(db: AsyncSession, ip: str) -> bool:
    existing = (
        await db.execute(select(BlockedIP).where(BlockedIP.ip_address == ip))
    ).scalar_one_or_none()
    if not existing:
        return False
    await db.delete(existing)
    await db.flush()
    await _uncache_block(ip)
    return True


async def list_blocked(db: AsyncSession, skip: int, limit: int) -> tuple[list[BlockedIP], int]:
    total = (await db.execute(select(func.count()).select_from(BlockedIP))).scalar_one()
    rows = (
        (
            await db.execute(
                select(BlockedIP).order_by(BlockedIP.created_at.desc()).offset(skip).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


async def sync_redis_from_db(db: AsyncSession) -> None:
    """Reload persisted blocks into Redis, e.g. after a Redis restart."""
    now = datetime.now(timezone.utc)
    rows = (await db.execute(select(BlockedIP))).scalars().all()
    for row in rows:
        if row.expires_at is not None and _as_utc(row.expires_at) <= now:
            continue
        await _cache_block(row.ip_address, row.expires_at)
