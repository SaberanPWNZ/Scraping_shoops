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


async def _fail(times, ip="1.2.3.4", email="a@b.com"):
    for _ in range(times):
        await login_throttle.register_failure(ip, email)


async def testLoginThrottleLocksAccountAfterMaxFailures(counterRedis):
    await _fail(settings.LOGIN_MAX_FAILURES_PER_ACCOUNT - 1)
    assert await login_throttle.retry_after("1.2.3.4", "a@b.com") is None

    await _fail(1)
    assert await login_throttle.retry_after("1.2.3.4", "A@B.com ") == 600
    assert await login_throttle.retry_after("5.6.7.8", "a@b.com") is None


async def testLoginThrottleLocksIpTryingManyAccounts(counterRedis):
    for i in range(settings.LOGIN_MAX_FAILURES_PER_IP):
        await _fail(1, email=f"user{i}@b.com")
    assert await login_throttle.retry_after("1.2.3.4", "new@b.com") == 600


async def testLoginThrottleResetClearsAccountCounter(counterRedis):
    await _fail(settings.LOGIN_MAX_FAILURES_PER_ACCOUNT)
    await login_throttle.reset("1.2.3.4", "a@b.com")
    assert await login_throttle.retry_after("1.2.3.4", "a@b.com") is None


async def testLoginThrottleFailsOpenWhenRedisDown():
    with patch("app.core.redis.get_redis", side_effect=ConnectionError("down")):
        assert await login_throttle.retry_after("1.2.3.4", "a@b.com") is None
        await login_throttle.register_failure("1.2.3.4", "a@b.com")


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


async def testSetStaffUpdatesOnlyStaffFlag():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.services.user_service import UserService
    from tests.fakes import FakeUow

    uow = FakeUow()
    user = SimpleNamespace(id=7, is_staff=False, is_active=True, email="a@b.ua")
    uow.users.get_by_id = AsyncMock(return_value=user)

    assert await UserService(uow).set_staff(7, True) is user
    assert user.is_staff is True and user.is_active is True
    uow.commit.assert_awaited_once()


def testSetStaffEndpointRequiresSuperuser():
    import inspect

    from app.api.current_user import get_current_active_superuser
    from app.api.v1.users import set_user_staff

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


PASSLIB_HASH_OF_STRONG_PASS = "$2b$12$6r83iLjIEpx6MBEsw5v2juTJP69SuV8bhhrn3G7M/8hYURhl8lUne"


def testPasswordsHashedByPasslibStillVerify():
    from app.core.security import verify_password

    assert verify_password("Str0ngPass!", PASSLIB_HASH_OF_STRONG_PASS)
    assert not verify_password("Str0ngPass?", PASSLIB_HASH_OF_STRONG_PASS)


def testPasswordsLongerThanBcryptLimitHashLikePasslibDid():
    from app.core.security import get_password_hash, verify_password

    long_password = "я" * 50
    hashed = get_password_hash(long_password)

    assert hashed.startswith("$2b$12$")
    assert verify_password(long_password, hashed)
    assert verify_password("я" * 36, hashed)


def testMalformedStoredHashIsRejectedNotRaised():
    from app.core.security import verify_password

    assert verify_password("anything", "not-a-bcrypt-hash") is False
