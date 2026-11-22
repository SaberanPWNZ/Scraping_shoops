import logging
from decimal import Decimal
from enum import Enum
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


class PriceVerdict(str, Enum):
    OK = "ok"
    INVALID = "invalid"
    SUSPICIOUS = "suspicious"


def evaluate_price(old: Optional[Decimal], new: Optional[Decimal]) -> PriceVerdict:
    if new is None:
        return PriceVerdict.OK
    if new <= 0 or new > Decimal(str(settings.PRICE_MAX_VALUE)):
        return PriceVerdict.INVALID
    if old is None or old <= 0:
        return PriceVerdict.OK
    ratio = max(new / old, old / new)
    if ratio > Decimal(str(settings.PRICE_SANITY_MAX_RATIO)):
        return PriceVerdict.SUSPICIOUS
    return PriceVerdict.OK


def _pending_key(scope: str, obj_id: int) -> str:
    return f"price_guard:{scope}:{obj_id}"


def confirm_suspicious(scope: str, obj_id: int, new: Decimal) -> bool:
    """True when the previous scan produced the same suspicious price."""
    from app.core.redis import get_redis

    key = _pending_key(scope, obj_id)
    try:
        r = get_redis()
        try:
            prev = r.get(key)
            if prev is not None and Decimal(prev.decode()) == new:
                r.delete(key)
                return True
            r.set(key, str(new), ex=settings.PRICE_CONFIRM_TTL)
            return False
        finally:
            r.close()
    except Exception as exc:
        logger.warning("price_guard: redis unavailable for %s: %s", key, exc)
        return False


def clear_pending(scope: str, obj_id: int) -> None:
    from app.core.redis import get_redis

    try:
        r = get_redis()
        try:
            r.delete(_pending_key(scope, obj_id))
        finally:
            r.close()
    except Exception as exc:
        logger.debug("price_guard: clear_pending failed: %s", exc)
