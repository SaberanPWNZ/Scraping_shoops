import asyncio
from unittest.mock import patch

import pytest

from app.core.config import Settings, settings
from app.services import login_throttle


class CounterRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def incr(self, key):
        self.store[key] = int(self.store.get(key, 0)) + 1
        return self.store[key]

    def expire(self, key, seconds):
        pass

    def ttl(self, key):
        return 600

    def delete(self, key):
        self.store.pop(key, None)

    def close(self):
        pass


@pytest.fixture
def counterRedis():
    fake = CounterRedis()
    with patch("app.core.redis.get_redis", return_value=fake):
        yield fake


def _fail(times, ip="1.2.3.4", email="a@b.com"):
    for _ in range(times):
        asyncio.run(login_throttle.register_failure(ip, email))


def testLoginThrottleLocksAccountAfterMaxFailures(counterRedis):
    _fail(settings.LOGIN_MAX_FAILURES_PER_ACCOUNT - 1)
    assert asyncio.run(login_throttle.retry_after("1.2.3.4", "a@b.com")) is None

    _fail(1)
    assert asyncio.run(login_throttle.retry_after("1.2.3.4", "A@B.com ")) == 600
    assert asyncio.run(login_throttle.retry_after("5.6.7.8", "a@b.com")) is None


def testLoginThrottleLocksIpTryingManyAccounts(counterRedis):
    for i in range(settings.LOGIN_MAX_FAILURES_PER_IP):
        _fail(1, email=f"user{i}@b.com")
    assert asyncio.run(login_throttle.retry_after("1.2.3.4", "new@b.com")) == 600


def testLoginThrottleResetClearsAccountCounter(counterRedis):
    _fail(settings.LOGIN_MAX_FAILURES_PER_ACCOUNT)
    asyncio.run(login_throttle.reset("1.2.3.4", "a@b.com"))
    assert asyncio.run(login_throttle.retry_after("1.2.3.4", "a@b.com")) is None


def testLoginThrottleFailsOpenWhenRedisDown():
    with patch("app.core.redis.get_redis", side_effect=ConnectionError("down")):
        assert asyncio.run(login_throttle.retry_after("1.2.3.4", "a@b.com")) is None
        asyncio.run(login_throttle.register_failure("1.2.3.4", "a@b.com"))


@pytest.mark.parametrize(
    "key,debug,should_fail",
    [
        ("your-secret-key-change-in-production", False, True),
        ("REPLACE_WITH_STRONG_KEY_run_openssl_rand_hex_32", False, True),
        ("short", False, True),
        ("your-secret-key-change-in-production", True, False),
        ("a" * 64, False, False),
    ],
)
def testEnsureSecureRejectsWeakKeysInProduction(key, debug, should_fail):
    s = Settings(SECRET_KEY=key, DEBUG=debug)
    if should_fail:
        with pytest.raises(RuntimeError):
            s.ensure_secure()
    else:
        s.ensure_secure()


def testSetStaffUpdatesOnlyStaffFlag():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.services.user_service import UserService

    service = UserService.__new__(UserService)
    service.repository = SimpleNamespace(
        get_by_id=AsyncMock(return_value=SimpleNamespace(id=7)),
        update=AsyncMock(return_value="updated"),
    )
    assert asyncio.run(service.set_staff(7, True)) == "updated"
    service.repository.update.assert_awaited_once_with(7, {"is_staff": True})


def testSetStaffEndpointRequiresSuperuser():
    from app.api.v1.users import set_user_staff
    from app.core.dependencies import get_current_active_superuser

    import inspect

    params = inspect.signature(set_user_staff).parameters
    assert params["current_user"].default.dependency is get_current_active_superuser


def testSecretKeyDenylistAndMinLengthComeFromEnv(monkeypatch):
    leaked = "k" * 64
    monkeypatch.setenv("SECRET_KEY_DENYLIST", f"something-else,{leaked}")
    monkeypatch.setenv("SECRET_KEY_MIN_LENGTH", "80")

    assert Settings(SECRET_KEY=leaked, DEBUG=False).insecure_settings() == [
        "SECRET_KEY is a placeholder"
    ]
    assert "shorter than 80" in Settings(SECRET_KEY="z" * 64).insecure_settings()[0]
