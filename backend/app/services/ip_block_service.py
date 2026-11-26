import asyncio
import logging
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from app.core.redis import get_redis
from app.domain.models.blocked_ip import BlockedIP
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError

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


class IPBlockService:
    """Blocks live in the database; Redis holds a copy the middleware checks on every request."""

    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def list(self, skip: int, limit: int) -> Tuple[List[BlockedIP], int]:
        return await self._uow.blocked_ips.page(skip, limit)

    async def block(
        self,
        ip: str,
        reason: Optional[str],
        blocked_by_id: Optional[int],
        expires_at: Optional[datetime],
    ) -> BlockedIP:
        entry = await self._uow.blocked_ips.get_by_ip(ip)
        if entry:
            entry.reason = reason
            entry.blocked_by_id = blocked_by_id
            entry.expires_at = expires_at
        else:
            entry = self._uow.blocked_ips.add(
                BlockedIP(
                    ip_address=ip,
                    reason=reason,
                    blocked_by_id=blocked_by_id,
                    expires_at=expires_at,
                )
            )
        await self._uow.commit()
        await self._uow.refresh(entry)
        await _cache_block(ip, expires_at)
        return entry

    async def unblock(self, ip: str) -> None:
        entry = await self._uow.blocked_ips.get_by_ip(ip)
        if not entry:
            raise NotFoundError("IP не знайдено")
        await self._uow.blocked_ips.remove(entry)
        await self._uow.commit()
        await _uncache_block(ip)

    async def sync_cache(self) -> None:
        now = datetime.now(timezone.utc)
        for row in await self._uow.blocked_ips.all():
            if row.expires_at is not None and _as_utc(row.expires_at) <= now:
                continue
            await _cache_block(row.ip_address, row.expires_at)
