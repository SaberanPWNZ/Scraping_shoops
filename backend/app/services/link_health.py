from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.config import settings

LINK_HEALTH_OK = "ok"
LINK_HEALTH_WARNING = "warning"
LINK_HEALTH_STALE = "stale"
LINK_HEALTH_FAILING = "failing"
LINK_HEALTH_PENDING = "pending"


def link_health(link, now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    failures = link.consecutive_failures or 0

    if link.last_attempt_at is None and link.last_success_at is None:
        return LINK_HEALTH_PENDING
    if failures >= settings.LINK_FAILURE_ALERT_THRESHOLD:
        return LINK_HEALTH_FAILING
    if link.last_success_at is None or now - link.last_success_at > timedelta(
        hours=settings.LINK_STALE_HOURS
    ):
        return LINK_HEALTH_STALE
    if failures > 0:
        return LINK_HEALTH_WARNING
    return LINK_HEALTH_OK


def link_health_fields(link) -> dict:
    return {
        "health": link_health(link),
        "last_attempt_at": link.last_attempt_at,
        "last_success_at": link.last_success_at,
        "last_error": link.last_error,
        "consecutive_failures": link.consecutive_failures or 0,
    }
