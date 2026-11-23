"""Brute-force protection for /auth/login: counts failed attempts per (IP, email) and per IP."""

import asyncio
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def _account_key(ip: str, email: str) -> str:
    return f"login_fail:acct:{ip}:{email.strip().lower()}"


def _ip_key(ip: str) -> str:
    return f"login_fail:ip:{ip}"


def _limits(ip: str, email: str) -> list:
    return [
        (_account_key(ip, email), settings.LOGIN_MAX_FAILURES_PER_ACCOUNT),
        (_ip_key(ip), settings.LOGIN_MAX_FAILURES_PER_IP),
    ]


def _retry_after(ip: str, email: str) -> Optional[int]:
    from app.core.redis import get_redis

    r = get_redis()
    try:
        for key, limit in _limits(ip, email):
            count = int(r.get(key) or 0)
            if count >= limit:
                ttl = r.ttl(key)
                return ttl if ttl and ttl > 0 else settings.LOGIN_LOCKOUT_SECONDS
        return None
    finally:
        r.close()


def _register_failure(ip: str, email: str) -> None:
    from app.core.redis import get_redis

    r = get_redis()
    try:
        for key, _ in _limits(ip, email):
            if r.incr(key) == 1:
                r.expire(key, settings.LOGIN_LOCKOUT_SECONDS)
    finally:
        r.close()


def _reset(ip: str, email: str) -> None:
    from app.core.redis import get_redis

    r = get_redis()
    try:
        r.delete(_account_key(ip, email))
    finally:
        r.close()


# Redis outages must not lock everyone out of the app, so every call fails open


async def retry_after(ip: str, email: str) -> Optional[int]:
    """Seconds until this IP may try again, or None if it is not locked out."""
    try:
        return await asyncio.to_thread(_retry_after, ip, email)
    except Exception as exc:
        logger.warning("login throttle check failed: %s", exc)
        return None


async def register_failure(ip: str, email: str) -> None:
    try:
        await asyncio.to_thread(_register_failure, ip, email)
    except Exception as exc:
        logger.warning("login throttle update failed: %s", exc)


async def reset(ip: str, email: str) -> None:
    try:
        await asyncio.to_thread(_reset, ip, email)
    except Exception as exc:
        logger.warning("login throttle reset failed: %s", exc)
