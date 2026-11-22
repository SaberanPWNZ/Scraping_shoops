from decimal import Decimal
from unittest.mock import patch

import pytest

from app.services.scraping.price_guard import (
    PriceVerdict,
    confirm_suspicious,
    evaluate_price,
)


class FakeRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        value = self.store.get(key)
        return value.encode() if value is not None else None

    def set(self, key, value, ex=None):
        self.store[key] = value

    def delete(self, key):
        self.store.pop(key, None)

    def expire(self, key, seconds):
        pass

    def close(self):
        pass


@pytest.fixture
def fakeRedis():
    fake = FakeRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        yield fake


@pytest.mark.parametrize(
    "old,new,expected",
    [
        (None, Decimal("12999"), PriceVerdict.OK),
        (Decimal("12999"), Decimal("11999"), PriceVerdict.OK),
        (Decimal("12999"), Decimal("6499"), PriceVerdict.OK),
        (Decimal("0"), Decimal("12999"), PriceVerdict.OK),
        (Decimal("12999"), None, PriceVerdict.OK),
        (Decimal("12999"), Decimal("1083"), PriceVerdict.SUSPICIOUS),
        (Decimal("1083"), Decimal("12999"), PriceVerdict.SUSPICIOUS),
        (Decimal("12999"), Decimal("0"), PriceVerdict.INVALID),
        (None, Decimal("1499912999"), PriceVerdict.INVALID),
    ],
)
def testEvaluatePrice(old, new, expected):
    assert evaluate_price(old, new) == expected


def testConfirmSuspiciousNeedsSamePriceTwice(fakeRedis):
    assert confirm_suspicious("link", 1, Decimal("1083")) is False
    assert confirm_suspicious("link", 1, Decimal("1083")) is True
    assert fakeRedis.store == {}


def testConfirmSuspiciousResetsOnDifferentPrice(fakeRedis):
    assert confirm_suspicious("link", 1, Decimal("1083")) is False
    assert confirm_suspicious("link", 1, Decimal("999")) is False
    assert confirm_suspicious("link", 1, Decimal("999")) is True


def testConfirmSuspiciousRedisDownRejects():
    with patch("app.core.redis.get_redis", side_effect=ConnectionError("down")):
        assert confirm_suspicious("link", 1, Decimal("1083")) is False
