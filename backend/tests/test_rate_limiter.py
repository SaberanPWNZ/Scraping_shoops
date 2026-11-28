from unittest.mock import patch

import pytest

from app.core.config import settings
from app.services.refresh_service import spread_schedule
from app.services.scraping.rate_limiter import (
    DomainRateLimitedError,
    domain_interval,
    domain_of,
    reserve_slot,
)


class SlotRedis:
    """Python twin of _RESERVE_SLOT_LUA."""

    def __init__(self):
        self.store = {}

    def get(self, key):
        value = self.store.get(key)
        return str(value).encode() if value is not None else None

    def set(self, key, value, ex=None):
        self.store[key] = value

    def delete(self, key):
        self.store.pop(key, None)

    def eval(self, _script, _numkeys, key, now, interval, max_wait):
        slot = max(now, self.store.get(key, 0))
        if slot - now > max_wait:
            return -1
        self.store[key] = slot + interval
        return slot

    def close(self):
        pass


@pytest.fixture
def slotRedis():
    fake = SlotRedis()
    with (
        patch("app.core.redis.get_redis", return_value=fake),
        patch.object(settings, "SCRAPE_DOMAIN_JITTER", 0),
        patch.object(settings, "SCRAPE_DOMAIN_MIN_INTERVAL", 3.0),
        patch.object(settings, "SCRAPE_DOMAIN_MAX_WAIT", 10),
        patch("app.services.scraping.rate_limiter.time.time", return_value=1000.0),
    ):
        yield fake


def testDomainOfStripsWww():
    assert domain_of("https://www.Rozetka.com.ua/ua/p1/") == "rozetka.com.ua"


def testDomainIntervalOverride():
    with patch.object(settings, "SCRAPE_DOMAIN_INTERVALS", "rozetka.com.ua=6, telemart.ua=5"):
        assert domain_interval("rozetka.com.ua") == 6.0
        assert domain_interval("hard.rozetka.com.ua") == 6.0
        assert domain_interval("telemart.ua") == 5.0
        assert domain_interval("moyo.ua") == settings.SCRAPE_DOMAIN_MIN_INTERVAL


def testReserveSlotQueuesRequestsPerDomain(slotRedis):
    assert reserve_slot("https://rozetka.com.ua/a") == 0
    assert reserve_slot("https://rozetka.com.ua/b") == 3.0
    assert reserve_slot("https://rozetka.com.ua/c") == 6.0
    assert reserve_slot("https://moyo.ua/a") == 0


def testReserveSlotRaisesWhenQueueTooLong(slotRedis):
    for _ in range(4):
        reserve_slot("https://rozetka.com.ua/a")
    with pytest.raises(DomainRateLimitedError):
        reserve_slot("https://rozetka.com.ua/a")


def testSpreadScheduleInterleavesDomainsAndFitsWindow():
    jobs = [("t", i, "https://rozetka.com.ua/p") for i in range(4)] + [
        ("t", 10 + i, "https://moyo.ua/p") for i in range(2)
    ]
    schedule = spread_schedule(jobs, 600)

    assert sorted(obj_id for _, obj_id, _ in schedule) == [0, 1, 2, 3, 10, 11]
    assert all(0 <= countdown < 600 for _, _, countdown in schedule)
    countdowns = [c for _, _, c in schedule]
    assert countdowns == sorted(countdowns)
    first_two_ids = {obj_id for _, obj_id, _ in schedule[:2]}
    assert any(i >= 10 for i in first_two_ids)


def testSpreadScheduleEmpty():
    assert spread_schedule([], 600) == []


def testPenaltyMultipliesIntervalAndClears(slotRedis):
    from app.services.scraping.rate_limiter import clear_domain_penalty, penalize_domain

    penalize_domain("https://rozetka.com.ua/a")
    penalize_domain("https://rozetka.com.ua/a")
    with patch.object(settings, "SCRAPE_DOMAIN_MAX_WAIT", 60):
        assert reserve_slot("https://rozetka.com.ua/a") == 0
        assert reserve_slot("https://rozetka.com.ua/b") == 12.0

    clear_domain_penalty("https://rozetka.com.ua/a")
    assert slotRedis.get("domain_penalty:rozetka.com.ua") is None


def testPenaltyIsCapped(slotRedis):
    from app.services.scraping.rate_limiter import penalize_domain

    for _ in range(10):
        penalize_domain("https://rozetka.com.ua/a")
    assert float(slotRedis.get("domain_penalty:rozetka.com.ua")) == settings.SCRAPE_BLOCK_MAX_FACTOR
