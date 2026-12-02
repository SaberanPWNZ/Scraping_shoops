import logging

from prometheus_client.core import CounterMetricFamily, GaugeMetricFamily

from app.core import redis as redis_client
from app.services.scrape_metrics import RedisScrapeMetrics

logger = logging.getLogger(__name__)

CELERY_QUEUE = "celery"
CELERY_UNACKED = "unacked"


class ScrapeMetricsCollector:
    def __init__(self, metrics: RedisScrapeMetrics | None = None):
        self._metrics = metrics or RedisScrapeMetrics()

    def describe(self):
        return []

    def collect(self):
        attempts = CounterMetricFamily(
            "pricepulse_scrape_attempts",
            "Scrape attempts per shop and outcome",
            labels=["shop", "outcome"],
        )
        seconds = CounterMetricFamily(
            "pricepulse_scrape_duration_seconds",
            "Time spent fetching shop pages",
            labels=["shop"],
        )
        queue = GaugeMetricFamily(
            "pricepulse_celery_queue_length",
            "Celery tasks by state in the Redis broker",
            labels=["state"],
        )
        try:
            snapshot = self._metrics.snapshot()
            r = redis_client.get_redis()
            try:
                waiting, reserved = r.llen(CELERY_QUEUE), r.hlen(CELERY_UNACKED)
            finally:
                r.close()
        except Exception as exc:
            logger.warning("scrape metrics unavailable: %s", exc)
            return
        for (shop, outcome), value in sorted(snapshot.attempts.items()):
            attempts.add_metric([shop, outcome], value)
        for shop, value in sorted(snapshot.seconds.items()):
            seconds.add_metric([shop], value)
        queue.add_metric(["waiting"], waiting)
        queue.add_metric(["reserved"], reserved)
        yield attempts
        yield seconds
        yield queue
