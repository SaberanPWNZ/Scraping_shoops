from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from celery.schedules import crontab
from sqlalchemy.dialects import postgresql

from app.core.config import settings
from app.infrastructure.repositories.item_price_repository import ItemPriceRepository
from app.infrastructure.repositories.item_repository import ItemRepository
from app.schemas.user import UserCreate, UserUpdate
from app.services.errors import ConflictError, NotFoundError
from app.services.scrape_progress import RefreshState
from app.services.stats_service import StatsService
from app.services.user_service import UserService
from app.tasks.schedule import beat_overview, describe
from tests.fakes import FakeUow


def _sql(db, call=-1) -> str:
    query = db.execute.await_args_list[call].args[0]
    return str(query.compile(dialect=postgresql.dialect()))


def _countingDb(value=5):
    result = MagicMock()
    result.scalar_one.return_value = value
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)
    return db


@pytest.mark.asyncio
async def testCreateUserStartsInactiveWithHashedPassword():
    uow = FakeUow()
    uow.users.email_exists = AsyncMock(return_value=False)
    data = UserCreate(email="new@b.ua", password="Str0ngPass!", first_name="Ivan")

    user = await UserService(uow).create_user(data)

    assert user.email == "new@b.ua" and user.first_name == "Ivan"
    assert user.password != "Str0ngPass!" and user.password.startswith("$2")
    assert user.is_active is False and user.is_approved is False
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testCreateUserWithTakenEmailIsConflict():
    uow = FakeUow()
    uow.users.email_exists = AsyncMock(return_value=True)

    with pytest.raises(ConflictError):
        await UserService(uow).create_user(UserCreate(email="a@b.ua", password="Str0ngPass!"))
    uow.users.add.assert_not_called()


@pytest.mark.asyncio
async def testUpdateUserChecksEmailOfOthersAndKeepsNulls():
    uow = FakeUow()
    user = SimpleNamespace(id=1, email="old@b.ua", first_name="Ivan")
    uow.users.get_by_id = AsyncMock(return_value=user)
    uow.users.email_exists = AsyncMock(return_value=True)
    service = UserService(uow)

    with pytest.raises(ConflictError):
        await service.update_user(1, UserUpdate(email="taken@b.ua"))
    uow.users.email_exists.assert_awaited_once_with("taken@b.ua", exclude_id=1)

    await service.update_user(1, UserUpdate(email="old@b.ua", first_name=None))
    assert user.first_name == "Ivan"


@pytest.mark.asyncio
async def testApproveActivatesUser():
    uow = FakeUow()
    user = SimpleNamespace(id=1, is_active=False, is_approved=False)
    uow.users.get_by_id = AsyncMock(return_value=user)

    await UserService(uow).approve_user(1)

    assert user.is_active is True and user.is_approved is True


@pytest.mark.asyncio
async def testMissingUserIsNotFoundEverywhere():
    service = UserService(FakeUow())
    for call in (
        service.get_user(1),
        service.approve_user(1),
        service.reject_user(1),
        service.set_staff(1, True),
    ):
        with pytest.raises(NotFoundError):
            await call


@pytest.mark.asyncio
async def testAuthenticateRejectsWrongPassword():
    from app.core.security import get_password_hash

    uow = FakeUow()
    user = SimpleNamespace(password=get_password_hash("right-pass"))
    uow.users.get_by_email = AsyncMock(return_value=user)
    service = UserService(uow)

    assert await service.authenticate_user("a@b.ua", "right-pass") is user
    assert await service.authenticate_user("a@b.ua", "wrong-pass") is None


def testCurrentUserAndServiceShareOneUnitOfWorkPerRequest():
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient

    from app.api.current_user import get_current_user, get_current_user_id
    from app.api.deps import get_user_service
    from app.infrastructure.unit_of_work import get_uow

    created = []

    async def fake_uow():
        uow = FakeUow()
        uow.users.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, is_active=True))
        created.append(uow)
        yield uow

    app = FastAPI()

    @app.get("/probe")
    async def probe(user=Depends(get_current_user), service=Depends(get_user_service)):
        return {"same": service._uow is created[0]}

    app.dependency_overrides[get_uow] = fake_uow
    app.dependency_overrides[get_current_user_id] = lambda: 1

    response = TestClient(app).get("/probe")

    assert response.json() == {"same": True}
    assert len(created) == 1


@pytest.mark.asyncio
async def testStatsCollectsAllCounters():
    uow = FakeUow()
    uow.items.count_unique_articles = AsyncMock(return_value=10)
    uow.partners.count_active = AsyncMock(return_value=4)
    uow.tasks.count_completed = AsyncMock(return_value=3)
    uow.links.count_active = AsyncMock(return_value=25)
    uow.items.count_available = AsyncMock(return_value=8)
    uow.prices.count_dumping = AsyncMock(return_value=2)

    assert await StatsService(uow).dashboard() == {
        "total_items": 10,
        "active_partners": 4,
        "completed_tasks": 3,
        "total_links": 25,
        "available_items": 8,
        "dumping_count": 2,
    }


@pytest.mark.asyncio
async def testUniqueArticleCountMatchesFormerRawSql():
    db = _countingDb(10)

    assert await ItemRepository(db).count_unique_articles() == 10

    sql = " ".join(_sql(db).split())
    assert "count(DISTINCT CASE WHEN (trim(coalesce(items_item.article," in sql
    assert "THEN CAST(items_item.id AS VARCHAR) ELSE upper(trim(items_item.article)) END)" in sql


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method, op", [("dumping", "<"), ("above_rrp", ">"), ("count_dumping", "<")]
)
async def testRrpQueriesCompareAvailablePrices(method, op):
    result = MagicMock()
    result.all.return_value = []
    result.scalar_one.return_value = 0
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    await getattr(ItemPriceRepository(db), method)()

    sql = _sql(db)
    assert f"items_itemprice.price {op} items_item.rrp_price" in sql
    assert "items_itemprice.is_available IS true" in sql
    assert "items_item.rrp_price IS NOT NULL" in sql


@pytest.mark.parametrize(
    "schedule, text",
    [
        (crontab(minute=0), "Щогодини"),
        (crontab(minute=15), "Щогодини о :15"),
        (crontab(minute="*/10"), "Кожні 10 хв"),
        (crontab(hour=9, minute=0), "Щодня о 9:00"),
        (crontab(hour=8, minute=30), "Щодня о 8:30"),
        (crontab(hour=9, minute=0, day_of_week="mon"), "Щопонеділка о 9:00"),
        (crontab(hour=18, minute=5, day_of_week="5"), "Щопʼятниці о 18:05"),
    ],
)
def testDescribeCrontab(schedule, text):
    assert describe(schedule) == text


def testDescribeFallsBackForUnusualSchedules():
    assert "crontab" in describe(crontab(hour=9, minute=0, day_of_month="1"))


def testBeatOverviewIsBuiltFromTheRealSchedule():
    from app.tasks.celery_app import BEAT_LABELS, celery_app

    overview = beat_overview()

    assert set(celery_app.conf.beat_schedule) <= set(BEAT_LABELS)
    by_task = {e["task"]: e for e in overview}
    assert by_task["send_dumping_report"]["schedule"] == "Щодня о 9:00"
    assert by_task["send_shop_health_report"]["schedule"] == "Щодня о 8:30"


@pytest.mark.asyncio
async def testBotExcelHasAllThreeSheets():
    import openpyxl

    from app.infrastructure.external import telegram_bot

    uow = FakeUow()
    row = SimpleNamespace(
        partner_name="Shop", article="A1", name="Wacom", price=90, rrp_price=100, status="ні"
    )
    uow.prices.dumping = AsyncMock(return_value=[row])
    uow.prices.above_rrp = AsyncMock(return_value=[])
    uow.prices.availability_mismatches = AsyncMock(return_value=[row])

    with patch.object(telegram_bot, "UnitOfWork", uow.factory()):
        buf = await telegram_bot._build_excel()

    wb = openpyxl.load_workbook(buf)
    assert wb.sheetnames == ["Демпінг", "Вище РРЦ", "Некоректна наявність"]
    assert [c.value for c in wb["Демпінг"][2]] == ["Shop", "A1", "Wacom", 90, 100, -10]
    assert [c.value for c in wb["Некоректна наявність"][2]] == ["Shop", "A1", "Wacom", "ні"]


def testScheduleReportsARunningRefreshAndSkippedRuns():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.current_user import get_current_user
    from app.api.deps import get_task_service
    from app.api.v1 import tasks
    from app.services.scrape_progress import RefreshState
    from app.services.task_service import PriceCheckStatus

    app = FastAPI()
    app.include_router(tasks.router, prefix="/tasks")
    app.dependency_overrides[get_current_user] = lambda: object()
    status = PriceCheckStatus(5, None, None, None)
    app.dependency_overrides[get_task_service] = lambda: SimpleNamespace(
        price_check_status=AsyncMock(return_value=status)
    )
    progress = SimpleNamespace(
        refresh_progress=lambda: RefreshState(10, 4, queueing=False), refresh_skips=lambda: 2
    )

    with patch.object(tasks, "RedisScrapeProgress", return_value=progress):
        body = TestClient(app).get("/tasks/schedule").json()

    assert body["beat_active"] is False
    assert body["refresh_skips"] == 2
    assert body["total_links"] == 5


def testOnlyASuperuserMayResetAStuckRefresh():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.current_user import get_current_user
    from app.api.deps import get_task_service
    from app.api.v1 import tasks

    app = FastAPI()
    app.include_router(tasks.router, prefix="/tasks")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        is_superuser=False, is_staff=True
    )
    service = SimpleNamespace(reset_stuck_refresh=MagicMock())
    app.dependency_overrides[get_task_service] = lambda: service

    assert TestClient(app).post("/tasks/refresh/reset").status_code == 403
    service.reset_stuck_refresh.assert_not_called()


@pytest.mark.parametrize(
    ("state", "started", "reset"),
    [
        (RefreshState(10, 4, False, started_at=0.0), None, None),
        (RefreshState(10, 10, False, started_at=1800.0), None, None),
        (
            RefreshState(10, 4, False, started_at=1800.0),
            "1970-01-01T00:30:00Z",
            "1970-01-01T02:00:00Z",
        ),
    ],
)
def testRefreshProgressShowsWhenAStuckRunWillBeReset(monkeypatch, state, started, reset):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.current_user import get_current_user
    from app.api.v1 import tasks

    monkeypatch.setattr(settings, "REFRESH_MAX_RUN_SECONDS", 5400)
    app = FastAPI()
    app.include_router(tasks.router, prefix="/tasks")
    app.dependency_overrides[get_current_user] = lambda: object()
    progress = SimpleNamespace(refresh_progress=lambda: state)

    with patch.object(tasks, "RedisScrapeProgress", return_value=progress):
        body = TestClient(app).get("/tasks/scrape-progress").json()

    assert (body["started_at"], body["auto_reset_at"]) == (started, reset)


def testBeatStartsWithTheConfiguredTimezone():
    from celery.beat import Scheduler

    from app.tasks.celery_app import celery_app

    assert celery_app.conf.timezone == settings.TIMEZONE
    scheduler = Scheduler(app=celery_app, lazy=False)
    assert scheduler.schedule
    for entry in scheduler.schedule.values():
        entry.is_due()
