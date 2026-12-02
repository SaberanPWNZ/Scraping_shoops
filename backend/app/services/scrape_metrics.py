import logging
import re
from dataclasses import dataclass, field

from app.core import redis as redis_client

logger = logging.getLogger(__name__)

METRICS_KEY = "metrics:scrape"
OUTCOME_OK = "ok"
OUTCOME_RATE_LIMITED = "rate_limited"
_SAFE_LABEL = re.compile(r"[^a-z0-9_-]+")


def shop_label(slug: str | None, partner_id: int) -> str:
    label = _SAFE_LABEL.sub("-", (slug or "").lower()).strip("-")
    return label or f"partner-{partner_id}"


@dataclass
class ScrapeMetricsSnapshot:
    attempts: dict[tuple[str, str], int] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)


class RedisScrapeMetrics:
    def __init__(self, key: str = METRICS_KEY):
        self._key = key

    def record(self, shop: str, outcome: str, seconds: float | None = None) -> None:
        try:
            r = redis_client.get_redis()
            try:
                pipe = r.pipeline(transaction=False)
                pipe.hincrby(self._key, f"attempts|{shop}|{outcome}", 1)
                if seconds is not None:
                    pipe.hincrbyfloat(self._key, f"seconds|{shop}", round(seconds, 3))
                pipe.execute()
            finally:
                r.close()
        except Exception as exc:
            logger.debug("scrape metrics: redis unavailable: %s", exc)

    def snapshot(self) -> ScrapeMetricsSnapshot:
        r = redis_client.get_redis()
        try:
            raw = r.hgetall(self._key)
        finally:
            r.close()
        snapshot = ScrapeMetricsSnapshot()
        for name, value in raw.items():
            kind, *labels = name.decode().split("|")
            if kind == "attempts" and len(labels) == 2:
                snapshot.attempts[(labels[0], labels[1])] = int(value)
            elif kind == "seconds" and len(labels) == 1:
                snapshot.seconds[labels[0]] = float(value)
        return snapshot


class NullScrapeMetrics:
    def record(self, shop: str, outcome: str, seconds: float | None = None) -> None:
        pass
