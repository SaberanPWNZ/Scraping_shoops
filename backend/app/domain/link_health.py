from datetime import UTC, datetime, timedelta
from typing import Literal

from app.core.config import settings

LINK_HEALTH_OK = "ok"
LINK_HEALTH_WARNING = "warning"
LINK_HEALTH_STALE = "stale"
LINK_HEALTH_FAILING = "failing"
LINK_HEALTH_PENDING = "pending"

LinkHealth = Literal["ok", "warning", "stale", "failing", "pending"]

PARSE_FAILURE = "parse"


def link_health(link, now: datetime | None = None) -> LinkHealth:
    now = now or datetime.now(UTC)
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


def summarize_shop_health(links_by_shop: dict[str, list], now: datetime | None = None) -> list:
    problems = []
    for shop, links in links_by_shop.items():
        if len(links) < settings.SHOP_ALERT_MIN_LINKS:
            continue
        healths = [link_health(link, now) for link in links]
        bad = sum(1 for h in healths if h in (LINK_HEALTH_FAILING, LINK_HEALTH_STALE))
        ratio = bad / len(links)
        if ratio >= settings.SHOP_ALERT_RATIO:
            problems.append({"shop": shop, "bad": bad, "total": len(links), "ratio": ratio})
    return sorted(problems, key=lambda p: p["ratio"], reverse=True)


def shop_parser_broken(total: int, failing: int) -> bool:
    if total < settings.SHOP_ALERT_MIN_LINKS:
        return False
    return failing / total >= settings.SHOP_PARSER_ALERT_RATIO


def link_health_fields(link) -> dict:
    return {
        "health": link_health(link),
        "last_attempt_at": link.last_attempt_at,
        "last_success_at": link.last_success_at,
        "last_error": link.last_error,
        "consecutive_failures": link.consecutive_failures or 0,
    }
