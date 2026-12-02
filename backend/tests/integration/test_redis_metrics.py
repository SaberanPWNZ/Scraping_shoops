import os

import pytest
from prometheus_client import CollectorRegistry, generate_latest

from app.api.metrics import ScrapeMetricsCollector
from app.core import redis as redis_client
from app.services.scrape_metrics import RedisScrapeMetrics

pytestmark = pytest.mark.skipif(
    os.environ.get("INTEGRATION_DB") != "1",
    reason="needs Redis: set INTEGRATION_DB=1",
)

KEY = "test:metrics:scrape"


@pytest.fixture
def isolatedRedis():
    yield


@pytest.fixture
def redis():
    r = redis_client.get_redis()
    r.delete(KEY, "celery", "unacked")
    yield r
    r.delete(KEY, "celery", "unacked")
    r.close()


def testRecordedAttemptsAreExposedAsPrometheusCounters(redis):
    metrics = RedisScrapeMetrics(KEY)
    metrics.record("rozetka", "ok", 1.25)
    metrics.record("rozetka", "ok", 0.75)
    metrics.record("rozetka", "rate_limited")
    redis.rpush("celery", "a", "b")
    redis.hset("unacked", "t1", "x")

    snapshot = metrics.snapshot()
    assert snapshot.attempts == {("rozetka", "ok"): 2, ("rozetka", "rate_limited"): 1}
    assert snapshot.seconds == {"rozetka": 2.0}

    registry = CollectorRegistry()
    registry.register(ScrapeMetricsCollector(metrics))
    text = generate_latest(registry).decode()
    assert 'pricepulse_scrape_attempts_total{outcome="ok",shop="rozetka"} 2.0' in text
    assert 'pricepulse_scrape_duration_seconds_total{shop="rozetka"} 2.0' in text
    assert 'pricepulse_celery_queue_length{state="waiting"} 2.0' in text
    assert 'pricepulse_celery_queue_length{state="reserved"} 1.0' in text
