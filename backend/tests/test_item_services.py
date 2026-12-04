from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.item import ItemCreate, ItemUpdate
from app.services.errors import ConflictError, NotFoundError
from app.services.item_service import ItemService
from app.services.scrape_progress import ScrapeProgress
from tests.fakes import FakeUow


class RecordingQueue:
    def __init__(self):
        self.links = []
        self.run_ids = []

    def link(self, link_id, run_id=None):
        self.links.append(link_id)
        self.run_ids.append(run_id)


class RecordingProgress:
    def __init__(self):
        self.started = []

    def start(self, total):
        self.started.append(total)
        return f"run-{len(self.started)}"


def _item(id, article=None, prices=(), status=None):
    return SimpleNamespace(id=id, article=article, prices=list(prices), status=status)


@pytest.mark.asyncio
async def testItemDetailListsLinkedPartnersThenOrphanPrices():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1))
    linked_price = SimpleNamespace(partner_id=10)
    orphan_price = SimpleNamespace(partner_id=20)
    uow.prices.for_item = AsyncMock(return_value=[linked_price, orphan_price])
    link = SimpleNamespace(partner_id=10)
    unknown_partner_link = SimpleNamespace(partner_id=30)
    uow.links.active_for_item = AsyncMock(return_value=[link, unknown_partner_link])
    partners = {10: "P10", 20: "P20"}
    uow.partners.get_many = AsyncMock(return_value=partners)

    _, rows = await ItemService(uow, RecordingQueue(), RecordingProgress()).detail(1)

    assert [(r.partner, r.link, r.price) for r in rows] == [
        ("P10", link, linked_price),
        ("P20", None, orphan_price),
    ]
    assert set(uow.partners.get_many.await_args.args[0]) == {10, 20, 30}


@pytest.mark.asyncio
async def testItemUpdateIgnoresNullFields():
    uow = FakeUow()
    item = SimpleNamespace(id=1, name="Old", brand="Wacom")
    uow.items.get_by_id = AsyncMock(return_value=item)

    service = ItemService(uow, RecordingQueue(), RecordingProgress())
    await service.update(1, ItemUpdate(name="New", brand=None))

    assert (item.name, item.brand) == ("New", "Wacom")
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testItemNotFoundAndPriceNotFound():
    service = ItemService(FakeUow(), RecordingQueue(), RecordingProgress())
    with pytest.raises(NotFoundError):
        await service.price_insights(1)
    with pytest.raises(NotFoundError):
        await service.rrp_history(1)
    service._uow.prices.get_by_item_and_partner = AsyncMock(return_value=None)
    with pytest.raises(NotFoundError):
        await service.delete_price(1, 2)


@pytest.mark.asyncio
async def testQueueAllStartsProgressQueuesAndLogsTask():
    uow = FakeUow()
    uow.links.active_ids = AsyncMock(return_value=[3, 4, 5])
    queue, progress = RecordingQueue(), RecordingProgress()

    assert await ItemService(uow, queue, progress).queue_all(user_id=7) == (3, "run-1")

    assert progress.started == [3]
    assert queue.links == [3, 4, 5]
    assert queue.run_ids == ["run-1"] * 3
    task = uow.tasks.add.call_args.args[0]
    assert (task.items_found, task.created_by_id, task.url) == (3, 7, "all-links")
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testQueueItemWithoutLinksDoesNothing():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, name="X"))
    uow.links.active_for_item = AsyncMock(return_value=[])

    assert await ItemService(uow, RecordingQueue(), RecordingProgress()).queue_item(1, 7) == 0
    uow.tasks.add.assert_not_called()
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testSingleItemScrapeDoesNotTouchBulkProgress():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, name="X"))
    uow.links.active_for_item = AsyncMock(return_value=[SimpleNamespace(id=9)])
    queue, progress = RecordingQueue(), RecordingProgress()

    await ItemService(uow, queue, progress).queue_item(1, 7)

    assert progress.started == [] and queue.run_ids == [None]


@pytest.mark.asyncio
async def testInsightsCombinePartnersFromAllSources():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1))
    uow.item_history.min_per_partner = AsyncMock(return_value={1: ("A", 90.0)})
    uow.item_history.avg_per_partner = AsyncMock(return_value={1: ("A", 100.456)})
    uow.prices.for_item = AsyncMock(
        return_value=[
            SimpleNamespace(partner_id=1, price=95, partner=None),
            SimpleNamespace(partner_id=2, price=5, partner=SimpleNamespace(name="Moyo")),
        ]
    )

    insights = await ItemService(uow, RecordingQueue(), RecordingProgress()).price_insights(1)

    by_partner = {i["partner_id"]: i for i in insights}
    assert by_partner[1]["partner_name"] == "A"
    assert by_partner[1]["avg_90d"] == 100.46 and by_partner[1]["below_avg_90d"] is True
    assert by_partner[2]["partner_name"] == "Moyo" and by_partner[2]["below_avg_90d"] is False


def testItemsStaticRoutesAreNotShadowedByItemId():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1 import items

    app = FastAPI()
    app.include_router(items.router, prefix="/items")

    client = TestClient(app)
    bad_header = {"Authorization": "Bearer bad"}

    assert client.get("/items/scrape-progress", headers=bad_header).status_code == 401
    assert client.get("/items/scrape-progress?token=bad").status_code == 401


def testProgressRejectsMalformedRunId():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.current_user import get_current_user, get_current_user_id
    from app.api.v1 import items, tasks

    app = FastAPI()
    app.include_router(items.router, prefix="/items")
    app.include_router(tasks.router, prefix="/tasks")
    app.dependency_overrides[get_current_user_id] = lambda: 1
    app.dependency_overrides[get_current_user] = lambda: object()
    client = TestClient(app)

    for path in ("/items/scrape-progress", "/tasks/scrape-progress"):
        assert client.get(f"{path}?run_id=scrape_progress:current").status_code == 422


class _FakeRedis:
    def __init__(self):
        self.store, self.ttl = {}, {}

    def pipeline(self):
        return self

    def execute(self):
        return []

    def set(self, key, value, ex=None):
        self.store[key], self.ttl[key] = str(value), ex

    def incr(self, key):
        self.store[key] = str(int(self.store.get(key, 0)) + 1)
        return int(self.store[key])

    def delete(self, *keys):
        for key in keys:
            self.store.pop(key, None)

    def expire(self, key, seconds):
        self.ttl[key] = seconds

    def get(self, key):
        return self.store.get(key)

    def mget(self, *keys):
        return [self.store.get(k) for k in keys]

    def exists(self, key):
        return int(key in self.store)

    def close(self):
        pass


def testScrapeProgressCountsOnlyTasksOfTheCurrentRun():
    redis = _FakeRedis()
    progress = ScrapeProgress(lambda: redis)

    first = progress.start(5)
    progress.increment(first)
    second = progress.start(3)
    progress.increment(second)
    progress.increment(first)
    progress.increment(None)

    assert first != second
    assert progress.read() == (3, 1)
    assert progress.read(first) == (5, 2)
    assert progress.read(second) == (3, 1)
    assert progress.read("f" * 32) == (0, 0)
    assert all(ttl == 7200 for ttl in redis.ttl.values())


def testRefreshProgressIgnoresManualRunsAndStaysActiveUntilDone():
    redis = _FakeRedis()
    progress = ScrapeProgress(lambda: redis)
    assert not progress.refresh_progress().active

    refresh = progress.start(2, scheduled_refresh=True)
    manual = progress.start(7)
    progress.increment(manual)
    progress.increment(refresh)

    assert progress.read() == (7, 1)
    state = progress.refresh_progress()
    assert (state.total, state.done, state.unfinished, state.active) == (2, 1, True, True)

    progress.increment(refresh)
    assert not progress.refresh_progress().active


def testRefreshSkipsAreCountedUntilTheNextScheduledRunStarts():
    redis = _FakeRedis()
    progress = ScrapeProgress(lambda: redis)

    assert [progress.record_refresh_skip() for _ in range(2)] == [1, 2]
    assert redis.ttl["scrape_progress:refresh_skips"] == 24 * 3600

    progress.start(3)
    assert progress.record_refresh_skip() == 3

    assert progress.refresh_skips() == 3
    progress.start(3, scheduled_refresh=True)
    assert progress.refresh_skips() == 0
    assert progress.record_refresh_skip() == 1


def testAbandonedRefreshNoLongerBlocksTheNextOne():
    redis = _FakeRedis()
    progress = ScrapeProgress(lambda: redis)
    run_id = progress.start(4, scheduled_refresh=True)
    other = progress.start(2)
    progress.record_refresh_skip()

    progress.abandon_refresh()

    assert not progress.refresh_progress().active
    assert progress.refresh_skips() == 0
    assert progress.is_abandoned(run_id)
    assert not progress.is_abandoned(other)
    assert not progress.is_abandoned(None)
    assert redis.ttl[f"scrape_progress:{run_id}:abandoned"] == 7200


def testRefreshRunRemembersWhenItStarted():
    redis = _FakeRedis()
    progress = ScrapeProgress(lambda: redis, clock=lambda: 1234.5)
    progress.start(4, scheduled_refresh=True)

    state = progress.refresh_progress()
    assert state.started_at == 1234.5
    assert state.overdue(1234.5 + 60, 60)
    assert not state.overdue(1234.5 + 59, 60)

    progress.abandon_refresh()
    assert progress.refresh_progress().started_at == 0


def testRunWithUnknownStartIsNeverOverdue():
    from app.services.scrape_progress import RefreshState

    assert not RefreshState(10, 4, False).overdue(10**10, 60)
    assert not RefreshState(10, 10, False, started_at=1.0).overdue(10**10, 60)


def testRefreshIsActiveWhileItsLinksAreBeingQueued():
    redis = _FakeRedis()
    redis.store["refresh_all_lock"] = "token"

    state = ScrapeProgress(lambda: redis).refresh_progress()
    assert state.active and not state.unfinished


def testIncrementAfterExpiryKeepsTtl():
    redis = _FakeRedis()
    ScrapeProgress(lambda: redis).increment("old-run")

    assert redis.ttl["scrape_progress:old-run:done"] == 7200


def testScrapeProgressIsEmptyWithoutRun():
    assert ScrapeProgress(lambda: _FakeRedis()).read() == (0, 0)


def testScrapeProgressReadsZerosWithoutRedis():
    def broken():
        raise ConnectionError("down")

    assert ScrapeProgress(broken).read() == (0, 0)
    assert not ScrapeProgress(broken).refresh_progress().active
    assert ScrapeProgress(broken).record_refresh_skip() == 0
    assert ScrapeProgress(broken).refresh_skips() == 0
    assert not ScrapeProgress(broken).is_abandoned("run")
    ScrapeProgress(broken).increment("run")


@pytest.mark.asyncio
async def testCreateRejectsArticleTakenIgnoringCase():
    uow = FakeUow()
    uow.items.get_by_article = AsyncMock(return_value=_item(7, article="CTL-1"))
    service = ItemService(uow, RecordingQueue(), RecordingProgress())

    with pytest.raises(ConflictError):
        await service.create(ItemCreate(name="Tablet", article=" ctl-1 "))
    uow.items.add.assert_not_called()


@pytest.mark.asyncio
async def testUpdateChecksArticleOnlyWhenItChanges():
    uow = FakeUow()
    item = _item(1, article="CTL-1")
    uow.items.get_by_id = AsyncMock(return_value=item)
    uow.items.get_by_article = AsyncMock(return_value=_item(2, article="CTL-2"))
    service = ItemService(uow, RecordingQueue(), RecordingProgress())

    await service.update(1, ItemUpdate(article="ctl-1"))
    with pytest.raises(ConflictError):
        await service.update(1, ItemUpdate(article="CTL-2"))
    uow.items.get_by_article.assert_awaited_once_with("CTL-2")


@pytest.mark.asyncio
async def testRrpHistoryListsChangesOfOneItem():
    uow = FakeUow()
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=7))
    uow.items.rrp_history = AsyncMock(return_value=[(7, "t1", 100), (7, "t2", None)])

    history = await ItemService(uow, RecordingQueue(), RecordingProgress()).rrp_history(7)

    assert history == [("t1", 100), ("t2", None)]
    uow.items.rrp_history.assert_awaited_once_with([7])
