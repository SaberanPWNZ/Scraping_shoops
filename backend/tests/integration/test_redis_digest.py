import os
from unittest.mock import patch

import pytest

from app.core import redis as redis_client
from app.services.notifications.digest import RedisDigestStore

pytestmark = pytest.mark.skipif(
    os.environ.get("INTEGRATION_DB") != "1",
    reason="needs Redis: set INTEGRATION_DB=1",
)


@pytest.fixture
def isolatedRedis():
    yield


@pytest.fixture
def store():
    key = "test:channel_digest"
    r = redis_client.get_redis()
    r.delete(key)
    yield RedisDigestStore(key)
    r.delete(key)
    r.close()


def testDrainReturnsEntriesInOrderAndEmptiesTheList(store):
    for i in range(3):
        store.push({"n": i})
    assert store.drain() == [{"n": 0}, {"n": 1}, {"n": 2}]
    assert store.drain() == []


def testRestorePutsEntriesBackBeforeNewerOnes(store):
    store.push({"n": 0})
    drained = store.drain()
    store.push({"n": 1})
    store.restore(drained)
    assert store.drain() == [{"n": 0}, {"n": 1}]


def testPushKeepsOnlyTheNewestEntries(store):
    with patch.object(redis_client.settings, "TELEGRAM_DIGEST_MAX_ENTRIES", 2):
        for i in range(4):
            store.push({"n": i})
    assert store.drain() == [{"n": 2}, {"n": 3}]
