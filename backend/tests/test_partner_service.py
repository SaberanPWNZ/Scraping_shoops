from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.infrastructure.repositories.item_repository import ItemPartnerLinkRepository
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError
from app.services.partner_service import PartnerService, slugify


class RecordingQueue:
    def __init__(self):
        self.links = []

    def link(self, link_id: int) -> None:
        self.links.append(link_id)


def _fakeUow():
    uow = MagicMock()
    uow.commit = AsyncMock()
    uow.refresh = AsyncMock()
    for repo in ("items", "prices", "links", "partners", "tasks"):
        r = getattr(uow, repo)
        r.add = MagicMock(side_effect=lambda obj: obj)
        r.remove = AsyncMock()
        r.get_by_id = AsyncMock(return_value=None)
    uow.partners.get_by_slug = AsyncMock(return_value=None)
    uow.links.find = AsyncMock(return_value=None)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=None)
    return uow


def _sql(db) -> str:
    query = db.execute.await_args.args[0]
    return str(query.compile(dialect=postgresql.dialect()))


@pytest.mark.asyncio
async def testActiveForPartnerLoadsItemAndPriceInOneQuery():
    link, item, price = MagicMock(), MagicMock(), MagicMock()
    result = MagicMock()
    result.all.return_value = [(link, item, price), (link, item, None)]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    rows = await ItemPartnerLinkRepository(db).active_for_partner(7)

    assert rows == [(link, item, price), (link, item, None)]
    db.execute.assert_awaited_once()
    sql = _sql(db)
    assert "JOIN items_item ON" in sql and "LEFT OUTER JOIN items_itemprice ON" in sql
    db.get.assert_not_called()


@pytest.mark.asyncio
async def testProblemsQueryFiltersFailingAndStaleLinks():
    result = MagicMock()
    result.all.return_value = []
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    await ItemPartnerLinkRepository(db).problems(datetime(2026, 1, 1, tzinfo=timezone.utc))

    sql = _sql(db)
    assert "consecutive_failures >" in sql and "last_success_at <" in sql


@pytest.mark.asyncio
async def testDetailUsesSingleRepositoryCall():
    uow = _fakeUow()
    partner = MagicMock(id=3)
    uow.partners.get_by_slug = AsyncMock(return_value=partner)
    uow.links.active_for_partner = AsyncMock(return_value=["row"])

    assert await PartnerService(uow, RecordingQueue()).detail("shop") == (partner, ["row"])
    uow.links.active_for_partner.assert_awaited_once_with(3)


@pytest.mark.asyncio
async def testDetailRaisesNotFoundForUnknownSlug():
    with pytest.raises(NotFoundError):
        await PartnerService(_fakeUow(), RecordingQueue()).detail("nope")


@pytest.mark.asyncio
async def testCreateRejectsDuplicateSlug():
    uow = _fakeUow()
    uow.partners.get_by_slug = AsyncMock(return_value=MagicMock())

    with pytest.raises(ConflictError):
        await PartnerService(uow, RecordingQueue()).create("Rozetka", None)
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testCreateLinkCommitsThenQueuesScrape():
    uow = _fakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=MagicMock(id=2))
    uow.items.get_by_id = AsyncMock(return_value=MagicMock(article="ART"))

    async def assignId(obj):
        obj.id = 55

    uow.refresh = AsyncMock(side_effect=assignId)
    queue = RecordingQueue()

    link = await PartnerService(uow, queue).create_link(2, 1, "https://shop.com/p", None)

    assert link.partner_article == "ART"
    uow.commit.assert_awaited_once()
    assert queue.links == [55]


@pytest.mark.asyncio
async def testCreateLinkRejectsDuplicate():
    uow = _fakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=MagicMock(id=2))
    uow.items.get_by_id = AsyncMock(return_value=MagicMock())
    uow.links.find = AsyncMock(return_value=MagicMock())
    queue = RecordingQueue()

    with pytest.raises(ConflictError):
        await PartnerService(uow, queue).create_link(2, 1, "https://shop.com/p", None)
    assert queue.links == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "new_url, expected",
    [("https://shop.com/new", [9]), ("https://shop.com/old", []), (None, [])],
)
async def testUpdateLinkRequeuesOnlyWhenUrlChanges(new_url, expected):
    uow = _fakeUow()
    link = MagicMock(id=9, partner_url="https://shop.com/old", is_active=True)
    uow.links.get_by_id = AsyncMock(return_value=link)
    queue = RecordingQueue()

    await PartnerService(uow, queue).update_link(9, new_url, "A1")

    assert queue.links == expected
    assert link.partner_article == "A1"


@pytest.mark.asyncio
async def testDeleteLinkAlsoRemovesItsPrice():
    uow = _fakeUow()
    link = MagicMock(item_id=1, partner_id=2)
    price = MagicMock()
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=price)

    await PartnerService(uow, RecordingQueue()).delete_link(5)

    uow.prices.remove.assert_awaited_once_with(price)
    uow.links.remove.assert_awaited_once_with(link)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testQueueScrapeQueuesEveryActiveLinkAndLogsTask():
    uow = _fakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=MagicMock(id=2))
    uow.links.active_ids_for_partner = AsyncMock(return_value=[4, 5])
    queue = RecordingQueue()

    assert await PartnerService(uow, queue).queue_scrape(2, user_id=1) == 2
    assert queue.links == [4, 5]
    assert uow.tasks.add.call_args.args[0].items_found == 2


def testSlugify():
    assert slugify("  Wo Shop_UA ") == "wo-shop-ua"


@pytest.mark.asyncio
async def testUnitOfWorkRollsBackOnErrorAndAlwaysCloses():
    session = AsyncMock()

    with pytest.raises(RuntimeError):
        async with UnitOfWork(lambda: session):
            raise RuntimeError("boom")
    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()

    session = AsyncMock()
    async with UnitOfWork(lambda: session) as uow:
        await uow.commit()
    session.rollback.assert_not_awaited()
    session.close.assert_awaited_once()
