import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.infrastructure.repositories.audit_repository import AuditFilter, AuditLogRepository
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, NotFoundError
from app.services.ip_block_service import IPBlockService
from app.services.task_service import TaskService
from app.services.webhook_service import WebhookService
from tests.fakes import FakeUow


class RecordingQueue:
    def __init__(self):
        self.refreshes = []

    def refresh_all(self, task_id):
        self.refreshes.append(task_id)


class FakeClient:
    def __init__(self, fail_for=()):
        self.posts = []
        self._fail_for = fail_for

    def __call__(self, timeout):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, content, headers):
        self.posts.append((url, content, headers))
        if url in self._fail_for:
            raise ConnectionError("down")
        return SimpleNamespace(status_code=200)


@pytest.mark.asyncio
async def testWebhookDispatchSignsBodyAndSurvivesFailingHook():
    uow = FakeUow()
    hooks = [
        SimpleNamespace(id=1, url="https://a.example/hook", secret="s3cret"),
        SimpleNamespace(id=2, url="https://b.example/hook", secret=None),
    ]
    uow.webhooks.subscribed_to = AsyncMock(return_value=hooks)
    client = FakeClient(fail_for=("https://a.example/hook",))

    await WebhookService(uow, client_factory=client).dispatch("price_change", {"item_id": 1})

    assert [p[0] for p in client.posts] == ["https://a.example/hook", "https://b.example/hook"]
    body = client.posts[0][1]
    assert json.loads(body) == {"event": "price_change", "item_id": 1}
    expected = hmac.new(b"s3cret", body.encode(), hashlib.sha256).hexdigest()
    assert client.posts[0][2]["X-Webhook-Signature"] == expected
    assert "X-Webhook-Signature" not in client.posts[1][2]


@pytest.mark.asyncio
async def testWebhookDispatchSkipsClientWithoutSubscribers():
    uow = FakeUow()
    uow.webhooks.subscribed_to = AsyncMock(return_value=[])
    client = FakeClient()

    await WebhookService(uow, client_factory=client).dispatch("price_change", {})

    assert client.posts == []


@pytest.mark.asyncio
async def testWebhookOfAnotherUserIsNotFound():
    uow = FakeUow()
    uow.webhooks.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, user_id=2))
    service = WebhookService(uow)

    for call in (service.update(1, 1, {"is_active": False}), service.delete(1, 1)):
        with pytest.raises(NotFoundError):
            await call
    uow.commit.assert_not_awaited()


async def testWebhookRepositoryIgnoresUnknownEvents():
    from app.infrastructure.repositories.webhook_repository import WebhookRepository

    db = AsyncMock()
    assert await WebhookRepository(db).subscribed_to("nope") == []
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def testAuditSearchAppliesFiltersAndCounts():
    rows = MagicMock()
    rows.scalars.return_value.all.return_value = ["row"]
    total = MagicMock()
    total.scalar.return_value = 7
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[total, rows])

    f = AuditFilter(user_id=3, action="items.update", q="wacom")
    result = await AuditLogRepository(db).search(f, skip=0, limit=50)

    assert result == (["row"], 7)
    sql = str(db.execute.await_args_list[1].args[0].compile(dialect=postgresql.dialect()))
    assert "audit_log_entry.user_id = %(user_id_1)s" in sql
    assert "audit_log_entry.action = %(action_1)s" in sql
    assert "audit_log_entry.path ILIKE" in sql and "LIMIT" in sql


@pytest.mark.asyncio
async def testAuditRecordTruncatesAndCommits():
    uow = FakeUow()

    await AuditService(uow).record(
        user_id=1,
        user_email="a@b.ua",
        method="put",
        path="/api/v1/items/5",
        status_code=200,
        payload=None,
        query="q" * 600,
        ip_address="203.0.113.7",
        user_agent="x" * 400,
    )

    entry = uow.audit_logs.add.call_args.args[0]
    assert (entry.method, entry.action, entry.resource_id) == ("PUT", "items.update", 5)
    assert len(entry.query) == 500 and len(entry.user_agent) == 300
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testAuditMiddlewareRecordsRealClientIp():
    from app.core.audit_middleware import AuditMiddleware

    uow = FakeUow()

    async def app(scope, receive, send):
        await receive()
        await send({"type": "http.response.start", "status": 201})

    async def receive():
        return {"type": "http.request", "body": b'{"password": "x"}'}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/partners/",
        "headers": [(b"x-real-ip", b"203.0.113.7")],
        "client": ("172.18.0.5", 1234),
        "query_string": b"",
    }
    with patch("app.core.audit_middleware.UnitOfWork", uow.factory()):
        await AuditMiddleware(app)(scope, receive, AsyncMock())

    entry = uow.audit_logs.add.call_args.args[0]
    assert entry.ip_address == "203.0.113.7"
    assert entry.status_code == 201
    assert entry.payload == {"json": {"password": "***"}}


def testTokenUserIdRejectsGarbage():
    from app.core.audit_middleware import _token_user_id

    assert _token_user_id(None) is None
    assert _token_user_id("Basic abc") is None
    assert _token_user_id("Bearer not-a-jwt") is None


@pytest.mark.asyncio
async def testBlockIpCommitsThenCachesWithTtl():
    uow = FakeUow()
    expires = datetime.now(timezone.utc) + timedelta(hours=1)

    with patch("app.services.ip_block_service._cache_block", new_callable=AsyncMock) as cache:
        entry = await IPBlockService(uow).block("203.0.113.7", "spam", 1, expires)

    assert entry.ip_address == "203.0.113.7"
    uow.commit.assert_awaited_once()
    cache.assert_awaited_once_with("203.0.113.7", expires)


@pytest.mark.asyncio
async def testUnblockUnknownIpIsNotFound():
    uow = FakeUow()
    with patch("app.services.ip_block_service._uncache_block", new_callable=AsyncMock) as uncache:
        with pytest.raises(NotFoundError):
            await IPBlockService(uow).unblock("203.0.113.7")
    uncache.assert_not_awaited()


@pytest.mark.asyncio
async def testSyncCacheSkipsExpiredBlocks():
    uow = FakeUow()
    now = datetime.now(timezone.utc)
    uow.blocked_ips.all = AsyncMock(
        return_value=[
            SimpleNamespace(ip_address="1.1.1.1", expires_at=None),
            SimpleNamespace(ip_address="2.2.2.2", expires_at=now - timedelta(minutes=1)),
            SimpleNamespace(ip_address="3.3.3.3", expires_at=now + timedelta(hours=1)),
        ]
    )
    with patch("app.services.ip_block_service._cache_block", new_callable=AsyncMock) as cache:
        await IPBlockService(uow).sync_cache()

    assert [c.args[0] for c in cache.await_args_list] == ["1.1.1.1", "3.3.3.3"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "user, allowed",
    [
        (SimpleNamespace(id=1, is_staff=False, is_superuser=False), True),
        (SimpleNamespace(id=2, is_staff=False, is_superuser=False), False),
        (SimpleNamespace(id=2, is_staff=True, is_superuser=False), True),
    ],
)
async def testDeleteTaskOnlyByOwnerOrStaff(user, allowed):
    uow = FakeUow()
    uow.tasks.get_by_id = AsyncMock(return_value=SimpleNamespace(id=9, created_by_id=1))
    service = TaskService(uow, RecordingQueue())

    if allowed:
        await service.delete(9, user)
        uow.commit.assert_awaited_once()
    else:
        with pytest.raises(NotFoundError):
            await service.delete(9, user)
        uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testQueueRefreshAllCommitsTaskBeforeQueueing():
    uow = FakeUow()

    async def assignId(obj):
        obj.id = 31

    uow.refresh = AsyncMock(side_effect=assignId)
    queue = RecordingQueue()

    task = await TaskService(uow, queue).queue_refresh_all(user_id=1)

    assert task.status == "running" and queue.refreshes == [31]


@pytest.mark.asyncio
async def testFailedSheetImportIsRecordedOnTheTask():
    uow = FakeUow()
    stored = SimpleNamespace(id=4, status="running")

    def keepId(obj):
        obj.id = 4
        return obj

    uow.tasks.add = MagicMock(side_effect=keepId)
    uow.tasks.get_by_id = AsyncMock(return_value=stored)
    sheets = MagicMock(import_items=AsyncMock(side_effect=ValueError("bad sheet")))

    service = TaskService(uow, RecordingQueue(), sheets_factory=lambda session: sheets)
    with pytest.raises(ConflictError):
        await service.import_sheets("sheet-1", "Лист1", user_id=1)

    uow.rollback.assert_awaited_once()
    assert stored.status == "failed" and stored.error_message == "bad sheet"
    assert uow.commit.await_count == 2


@pytest.mark.asyncio
async def testSheetImportAggregatesAllSheets():
    uow = FakeUow()
    stored = SimpleNamespace(id=4)
    uow.tasks.get_by_id = AsyncMock(return_value=stored)
    result = {
        "total_rows": 2,
        "created": 1,
        "updated": 1,
        "skipped": 0,
        "errors": [],
        "items_created": ["a"],
        "items_updated": ["b"],
        "items_skipped": [],
    }
    sheets = MagicMock(import_items=AsyncMock(return_value=result))

    service = TaskService(uow, RecordingQueue(), sheets_factory=lambda session: sheets)
    _, summary = await service.import_sheets("sheet-1", "A, B", user_id=1)

    assert sheets.import_items.await_count == 2
    assert (summary.total_rows, summary.created, summary.updated) == (4, 2, 2)
    assert stored.status == "completed" and stored.items_found == 4


@pytest.mark.asyncio
async def testPriceCheckStatusFindsOldestLink():
    uow = FakeUow()
    oldest = datetime(2026, 1, 1, tzinfo=timezone.utc)
    uow.links.count_active = AsyncMock(return_value=12)
    uow.prices.check_bounds = AsyncMock(return_value=(datetime.now(timezone.utc), oldest))
    uow.prices.checked_at = AsyncMock(
        return_value=(SimpleNamespace(item_id=1, partner_id=2), "Wacom", "Rozetka")
    )
    uow.links.first_active_url = AsyncMock(return_value=None)

    status = await TaskService(uow, RecordingQueue()).price_check_status()

    assert status.total_links == 12
    assert status.oldest_link.item_name == "Wacom" and status.oldest_link.url == ""
    uow.links.first_active_url.assert_awaited_once_with(1, 2)


def testConfiguredSheetsPairsNamesWithGids():
    from app.core.config import settings
    from app.services.google_sheets_service import configured_sheets

    with (
        patch.object(settings, "GOOGLE_SHEET_NAMES", "A, B"),
        patch.object(settings, "GOOGLE_SHEET_GIDS", "11"),
    ):
        assert configured_sheets() == [("A", "11"), ("B", "")]
        assert configured_sheets("C") == [("C", "11")]
        assert configured_sheets(" , ") == [("", "11")]


def testLegacyTablesAreNotUsedOutsideModels():
    import re
    from pathlib import Path

    legacy = re.compile(r"\b(PartnerItem|PriceHistory|ArticleMapping|TaskLog|models\.legacy)\b")
    app_dir = Path(__file__).resolve().parents[1] / "app"
    offenders = [
        str(path.relative_to(app_dir))
        for path in app_dir.rglob("*.py")
        if "domain/models" not in path.as_posix() and legacy.search(path.read_text())
    ]
    assert offenders == []


def testLegacyModelsStillCascadeFromPartnerAndTrackedUrl():
    from sqlalchemy.orm import configure_mappers

    from app.domain.models.legacy import PartnerItem, TaskLog
    from app.domain.models.partner import Partner, ProductURL

    configure_mappers()
    assert Partner.partner_items.property.mapper.class_ is PartnerItem
    assert "delete" in Partner.partner_items.property.cascade
    assert ProductURL.task_logs.property.mapper.class_ is TaskLog


def testWebhookOutAcceptsModelTimestamps():
    from app.api.v1.webhooks import WebhookOut
    from app.domain.models.webhook import Webhook

    created = datetime(2026, 11, 26, 9, 0, tzinfo=timezone.utc)
    hook = Webhook(
        id=1,
        url="https://a.example/hook",
        is_active=True,
        on_price_change=True,
        on_availability_change=False,
        created_at=created,
    )

    dumped = WebhookOut.model_validate(hook).model_dump(mode="json")

    assert dumped["created_at"] == "2026-11-26T09:00:00Z"
