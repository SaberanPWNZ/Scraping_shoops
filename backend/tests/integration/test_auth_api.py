import os

import pytest

from app.core import redis as redis_client
from app.core.config import settings
from app.core.security import create_refresh_token, get_password_hash
from app.domain.models.user import User

pytestmark = pytest.mark.skipif(
    os.environ.get("INTEGRATION_DB") != "1",
    reason="needs a migrated Postgres and Redis: set INTEGRATION_DB=1",
)

PASSWORD = "Str0ngPass!"
IP = "198.51.100.7"


@pytest.fixture
def isolatedRedis():
    yield


@pytest.fixture(autouse=True)
def cleanThrottle():
    def wipe():
        r = redis_client.get_redis()
        keys = list(r.scan_iter(f"login_fail:*{IP}*"))
        if keys:
            r.delete(*keys)
        r.close()

    wipe()
    yield
    wipe()


@pytest.fixture
async def users(sessionFactory):
    async with sessionFactory() as s:
        rows = {
            "active": User(email="active@pp-review.com.ua", is_approved=True),
            "pending": User(email="pending@pp-review.com.ua", is_approved=False),
            "inactive": User(email="off@pp-review.com.ua", is_approved=True, is_active=False),
        }
        for user in rows.values():
            user.password = get_password_hash(PASSWORD)
            if user.is_active is None:
                user.is_active = True
        s.add_all(rows.values())
        await s.commit()
        return rows


@pytest.fixture
async def client():
    pytest.importorskip("prometheus_fastapi_instrumentator")
    import httpx

    from app.main import app

    transport = httpx.ASGITransport(app=app, client=(IP, 1))
    async with httpx.AsyncClient(transport=transport, base_url="http://t/api/v1") as c:
        yield c


async def _login(client, email, password=PASSWORD):
    return await client.post("/auth/login", data={"username": email, "password": password})


async def testLoginIssuesTokensThatOpenTheApi(client, users):
    response = await _login(client, "active@pp-review.com.ua")
    assert response.status_code == 200
    tokens = response.json()

    me = await client.get(
        "/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 200 and me.json()["email"] == "active@pp-review.com.ua"

    refused = await client.get(
        "/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert refused.status_code == 401


async def testLoginRejectsWrongPasswordPendingAndInactiveUsers(client, users):
    assert (await _login(client, "active@pp-review.com.ua", "Wrong-pass1")).status_code == 401
    assert (await _login(client, "nobody@pp-review.com.ua")).status_code == 401

    pending = await _login(client, "pending@pp-review.com.ua")
    assert pending.status_code == 403 and pending.json()["detail"] == "pending_approval"
    assert (await _login(client, "off@pp-review.com.ua")).status_code == 403


async def testRepeatedFailuresLockTheAccountEvenForTheRightPassword(client, users, monkeypatch):
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILURES_PER_ACCOUNT", 3)
    for _ in range(3):
        assert (await _login(client, "active@pp-review.com.ua", "Wrong-pass1")).status_code == 401

    locked = await _login(client, "active@pp-review.com.ua")
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0


async def testSuccessfulLoginResetsTheFailureCounter(client, users, monkeypatch):
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILURES_PER_ACCOUNT", 3)
    for _ in range(2):
        await _login(client, "active@pp-review.com.ua", "Wrong-pass1")
    assert (await _login(client, "active@pp-review.com.ua")).status_code == 200
    for _ in range(2):
        await _login(client, "active@pp-review.com.ua", "Wrong-pass1")
    assert (await _login(client, "active@pp-review.com.ua")).status_code == 200


async def testRefreshRotatesTokensOnlyForActiveUsers(client, users):
    tokens = (await _login(client, "active@pp-review.com.ua")).json()

    refreshed = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200 and refreshed.json()["access_token"]

    wrong_type = await client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert wrong_type.status_code == 401

    inactive = create_refresh_token({"sub": str(users["inactive"].id)})
    rejected = await client.post("/auth/refresh", json={"refresh_token": inactive})
    assert rejected.status_code == 401

    in_query = await client.post("/auth/refresh", params={"refresh_token": tokens["refresh_token"]})
    assert in_query.status_code == 422


async def testRegisteredUserWaitsForApproval(client, users):
    created = await client.post(
        "/auth/register",
        json={"email": "new@pp-review.com.ua", "password": PASSWORD, "first_name": "Нова"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["is_approved"] is False and "password" not in body

    duplicate = await client.post(
        "/auth/register", json={"email": "new@pp-review.com.ua", "password": PASSWORD}
    )
    assert duplicate.status_code in (400, 409)

    pending = await _login(client, "new@pp-review.com.ua")
    assert pending.status_code == 403
