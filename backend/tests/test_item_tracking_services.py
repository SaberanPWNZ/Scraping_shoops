from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.infrastructure.repositories.product_url_repository import ProductURLRepository
from app.schemas.item import ItemCreate, ItemUpdate
from app.services.errors import AlreadyExistsError, ConflictError, NotFoundError
from app.services.item_service import ItemService, dedupe_by_article
from app.services.scrape_progress import ScrapeProgress
from app.services.tracking_service import TrackingService, article_from_url
from tests.fakes import FakeUow


class RecordingQueue:
    def __init__(self):
        self.links = []
        self.run_ids = []
        self.product_urls = []

    def link(self, link_id, run_id=None):
        self.links.append(link_id)
        self.run_ids.append(run_id)

    def product_url(self, product_url_id):
        self.product_urls.append(product_url_id)


class RecordingProgress:
    def __init__(self):
        self.started = []

    def start(self, total):
        self.started.append(total)
        return f"run-{len(self.started)}"


def _item(id, article=None, prices=(), status=None):
    return SimpleNamespace(id=id, article=article, prices=list(prices), status=status)


def testDedupeKeepsItemWithPricesThenWithStatus():
    a = _item(1, "ART")
    b = _item(2, " art ", prices=[1])
    c = _item(3, "X", status=None)
    d = _item(4, "x", status="у наявності")
    e = _item(5, None)
    assert [i.id for i in dedupe_by_article([a, b, c, d, e])] == [2, 4, 5]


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
    service._uow.prices.get_by_item_and_partner = AsyncMock(return_value=None)
    with pytest.raises(NotFoundError):
        await service.delete_price(1, 2)


@pytest.mark.asyncio
async def testQueueAllStartsProgressQueuesAndLogsTask():
    uow = FakeUow()
    uow.links.active_ids = AsyncMock(return_value=[3, 4, 5])
    queue, progress = RecordingQueue(), RecordingProgress()

    assert await ItemService(uow, queue, progress).queue_all(user_id=7) == 3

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

    response = TestClient(app).get("/items/scrape-progress?token=bad")

    assert response.status_code == 401


@pytest.mark.asyncio
async def testTrackedUrlsListIsOneQuery():
    result = MagicMock()
    result.all.return_value = []
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    await ProductURLRepository(db).list_for_user_with_details(5)

    db.execute.assert_awaited_once()
    sql = str(db.execute.await_args.args[0].compile(dialect=postgresql.dialect()))
    assert "LEFT OUTER JOIN checker_productdata" in sql
    assert "LEFT OUTER JOIN items_item" in sql
    assert "checker_urlmatch.is_confirmed IS true" in sql


@pytest.mark.asyncio
async def testAddTrackedUrlTwiceIs409():
    uow = FakeUow()
    uow.product_urls.find_for_user = AsyncMock(return_value=MagicMock())
    queue = RecordingQueue()

    with pytest.raises(AlreadyExistsError) as err:
        await TrackingService(uow, queue).add(1, "https://rozetka.com.ua/p1/")
    assert err.value.status_code == 409
    assert queue.product_urls == []


@pytest.mark.asyncio
async def testAddTrackedUrlQueuesScrapeAfterCommit():
    uow = FakeUow()
    uow.product_urls.find_for_user = AsyncMock(return_value=None)

    async def assignId(obj):
        obj.id = 42

    uow.refresh = AsyncMock(side_effect=assignId)
    queue = RecordingQueue()

    tracked = await TrackingService(uow, queue).add(1, "https://rozetka.com.ua/p1/")

    assert tracked.url.user_id == 1 and tracked.data is None
    uow.commit.assert_awaited_once()
    assert queue.product_urls == [42]


@pytest.mark.asyncio
async def testOtherUsersUrlIsNotFound():
    uow = FakeUow()
    uow.product_urls.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1, user_id=2))
    service = TrackingService(uow, RecordingQueue())

    for call in (service.remove(1, 1), service.refresh(1, 1), service.link(1, 1, 5)):
        with pytest.raises(NotFoundError):
            await call
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testLinkRequiresScrapedUrl():
    uow = FakeUow()
    uow.product_urls.get_by_id = AsyncMock(
        return_value=SimpleNamespace(id=1, user_id=1, is_processed=False)
    )
    with pytest.raises(ConflictError):
        await TrackingService(uow, RecordingQueue()).link(1, 1, 5)


@pytest.mark.asyncio
async def testLinkConfirmsMatchStoresPriceAndQueuesLink():
    uow = FakeUow()
    url_obj = SimpleNamespace(
        id=1, user_id=1, is_processed=True, partner="rozetka", url="https://r.ua/a/p599/"
    )
    data = SimpleNamespace(id=8, article=None, price=2699, availability="in_stock")
    uow.product_urls.get_by_id = AsyncMock(return_value=url_obj)
    uow.product_data.get_by_url = AsyncMock(return_value=data)
    uow.items.get_by_id = AsyncMock(return_value=SimpleNamespace(id=5, name="Wacom"))
    rozetka = SimpleNamespace(id=3, name="Rozetka", slug="rozetka")
    uow.partner_domains.owner_of = AsyncMock(
        return_value=SimpleNamespace(partner_id=3, partner=rozetka)
    )
    uow.links.upsert_active = AsyncMock(return_value=77)
    uow.prices.upsert = AsyncMock()
    uow.url_matches.find = AsyncMock(return_value=None)
    uow.url_matches.confirmed = AsyncMock(return_value=[])
    queue = RecordingQueue()

    await TrackingService(uow, queue).link(1, 1, 5)

    uow.links.upsert_active.assert_awaited_once_with(5, 3, "p599", "https://r.ua/a/p599/")
    uow.prices.upsert.assert_awaited_once_with(5, 3, 2699, True)
    match = uow.url_matches.add.call_args.args[0]
    assert (match.item_id, match.is_confirmed, match.confirmed_by_id) == (5, True, 1)
    uow.commit.assert_awaited_once()
    assert queue.links == [77]


@pytest.mark.asyncio
async def testUnlinkDeactivatesMatchesAndLinks():
    uow = FakeUow()
    url_obj = SimpleNamespace(id=1, user_id=1, url="https://r.ua/p/")
    match, link = SimpleNamespace(is_confirmed=True), SimpleNamespace(is_active=True)
    uow.product_urls.get_by_id = AsyncMock(return_value=url_obj)
    uow.product_data.get_by_url = AsyncMock(return_value=SimpleNamespace(id=8))
    uow.url_matches.confirmed = AsyncMock(side_effect=[[match], []])
    uow.links.with_url = AsyncMock(return_value=[link])

    tracked = await TrackingService(uow, RecordingQueue()).unlink(1, 1)

    assert match.is_confirmed is False and link.is_active is False
    assert tracked.item is None


def testArticleFromUrlUsesLastSegment():
    assert article_from_url("https://telemart.ua/ua/products/wacom-ctl/") == "wacom-ctl"
    assert article_from_url("https://x.ua/" + "a" * 80) == "a" * 50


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

    def expire(self, key, seconds):
        self.ttl[key] = seconds

    def get(self, key):
        return self.store.get(key)

    def mget(self, *keys):
        return [self.store.get(k) for k in keys]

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
    assert all(ttl == 7200 for ttl in redis.ttl.values())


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
