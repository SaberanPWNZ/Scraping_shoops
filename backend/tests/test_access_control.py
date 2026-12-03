from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from jose import jwt

from app.api.current_user import (
    get_current_active_superuser,
    get_current_staff_user,
    get_current_user,
)
from app.api.middleware.ip_block import IPBlockMiddleware
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_token_type,
)
from app.infrastructure.unit_of_work import get_uow
from app.services import ip_block_service
from tests.fakes import FakeUow


class FakeRedis:
    def __init__(self):
        self.store = {}
        self.ttl = {}

    def exists(self, key):
        return int(key in self.store)

    def set(self, key, value, ex=None):
        self.store[key] = value
        self.ttl[key] = ex

    def delete(self, key):
        self.store.pop(key, None)


@pytest.fixture
def fakeRedis(monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(ip_block_service, "_redis_client", redis)
    return redis


def testAccessTokenRoundTripsAndIsNotARefreshToken():
    payload = decode_token(create_access_token({"sub": "7"}))

    assert payload["sub"] == "7"
    verify_token_type(payload, "access")
    with pytest.raises(HTTPException) as exc:
        verify_token_type(payload, "refresh")
    assert exc.value.status_code == 401


def testAccessTokenExpiresAfterTheConfiguredMinutes(monkeypatch):
    monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 30)
    before = datetime.now(UTC)

    payload = decode_token(create_access_token({"sub": "7"}))

    expires = datetime.fromtimestamp(payload["exp"], UTC)
    assert timedelta(minutes=29) < expires - before <= timedelta(minutes=31)


@pytest.mark.parametrize(
    "token",
    [
        create_access_token({"sub": "7"}, expires_delta=timedelta(seconds=-1)),
        jwt.encode({"sub": "7", "type": "access"}, "another-key", algorithm="HS256"),
        "not-a-jwt",
    ],
)
def testExpiredForgedOrGarbageTokensAreUnauthorized(token):
    with pytest.raises(HTTPException) as exc:
        decode_token(token)
    assert exc.value.status_code == 401


def _guarded_app(user):
    uow = FakeUow()
    uow.users.get_by_id = AsyncMock(return_value=user)

    async def fake_uow():
        yield uow

    app = FastAPI()

    @app.get("/me")
    async def me(current=Depends(get_current_user)):
        return {"id": current.id}

    @app.get("/staff")
    async def staff(current=Depends(get_current_staff_user)):
        return {"id": current.id}

    @app.get("/root")
    async def root(current=Depends(get_current_active_superuser)):
        return {"id": current.id}

    app.dependency_overrides[get_uow] = fake_uow
    return TestClient(app)


def _user(**flags):
    return SimpleNamespace(
        **{"id": 7, "is_active": True, "is_staff": False, "is_superuser": False, **flags}
    )


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    ("user", "headers", "status"),
    [
        (_user(), {}, 401),
        (_user(), _bearer(create_refresh_token({"sub": "7"})), 401),
        (None, _bearer(create_access_token({"sub": "7"})), 401),
        (_user(is_active=False), _bearer(create_access_token({"sub": "7"})), 403),
        (_user(), _bearer(create_access_token({"sub": "7"})), 200),
    ],
)
def testCurrentUserNeedsAValidAccessTokenOfAnActiveUser(user, headers, status):
    assert _guarded_app(user).get("/me", headers=headers).status_code == status


@pytest.mark.parametrize(
    ("flags", "staff", "root"),
    [
        ({}, 403, 403),
        ({"is_staff": True}, 200, 403),
        ({"is_superuser": True}, 200, 200),
    ],
)
def testStaffAndSuperuserGuards(flags, staff, root):
    client = _guarded_app(_user(**flags))
    headers = _bearer(create_access_token({"sub": "7"}))

    assert client.get("/staff", headers=headers).status_code == staff
    assert client.get("/root", headers=headers).status_code == root


def _protected_app():
    inner = FastAPI()

    @inner.get("/ping")
    async def ping():
        return {"ok": True}

    return TestClient(IPBlockMiddleware(inner))


def testBlockedIpGetsForbiddenBeforeReachingTheApp(fakeRedis):
    fakeRedis.store["ipblock:203.0.113.7"] = "1"
    client = _protected_app()

    blocked = client.get("/ping", headers={"X-Real-IP": "203.0.113.7"})
    allowed = client.get("/ping", headers={"X-Real-IP": "203.0.113.8"})

    assert (blocked.status_code, blocked.json()) == (403, {"detail": "Access denied"})
    assert allowed.status_code == 200


@pytest.mark.asyncio
async def testWithoutRealIpHeaderTheSocketAddressIsChecked(fakeRedis):
    fakeRedis.store["ipblock:198.51.100.4"] = "1"
    inner = AsyncMock()
    sent = []

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "headers": [], "client": ("198.51.100.4", 5000)}
    await IPBlockMiddleware(inner)(scope, AsyncMock(), send)

    inner.assert_not_awaited()
    assert sent[0]["status"] == 403


@pytest.mark.asyncio
async def testNonHttpTrafficIsNotChecked(fakeRedis):
    inner = AsyncMock()
    scope = {"type": "lifespan"}

    await IPBlockMiddleware(inner)(scope, "receive", "send")

    inner.assert_awaited_once_with(scope, "receive", "send")


@pytest.mark.asyncio
async def testRedisOutageDoesNotLockEveryoneOut(monkeypatch):
    broken = MagicMock()
    broken.exists.side_effect = ConnectionError("redis down")
    monkeypatch.setattr(ip_block_service, "_redis_client", broken)

    assert await ip_block_service.is_blocked("203.0.113.7") is False


@pytest.mark.asyncio
async def testTemporaryBlocksExpireInRedisAndPermanentOnesDoNot(fakeRedis):
    await ip_block_service._cache_block("203.0.113.7", datetime.now(UTC) + timedelta(hours=1))
    await ip_block_service._cache_block("203.0.113.8", None)
    await ip_block_service._cache_block("203.0.113.9", datetime.now(UTC) - timedelta(hours=1))

    assert 3500 < fakeRedis.ttl["ipblock:203.0.113.7"] <= 3600
    assert fakeRedis.ttl["ipblock:203.0.113.8"] is None
    assert fakeRedis.ttl["ipblock:203.0.113.9"] == 1

    await ip_block_service._uncache_block("203.0.113.8")
    assert not await ip_block_service.is_blocked("203.0.113.8")


@pytest.mark.asyncio
async def testNaiveExpiryIsTreatedAsUtc(fakeRedis):
    naive = (datetime.now(UTC) + timedelta(hours=1)).replace(tzinfo=None)

    await ip_block_service._cache_block("203.0.113.7", naive)

    assert 3500 < fakeRedis.ttl["ipblock:203.0.113.7"] <= 3600


@pytest.mark.asyncio
async def testRedisWriteFailuresAreLoggedNotRaised(monkeypatch):
    broken = MagicMock()
    broken.set.side_effect = ConnectionError("redis down")
    broken.delete.side_effect = ConnectionError("redis down")
    monkeypatch.setattr(ip_block_service, "_redis_client", broken)

    with patch.object(ip_block_service.logger, "warning") as warn:
        await ip_block_service._cache_block("203.0.113.7", None)
        await ip_block_service._uncache_block("203.0.113.7")

    assert warn.call_count == 2
