from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.infrastructure.repositories.partner_link_repository import ItemPartnerLinkRepository
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError
from app.services.partner_service import PartnerService, slugify
from tests.fakes import FakeUow


class RecordingQueue:
    def __init__(self):
        self.links = []

    def link(self, link_id: int, run_id=None) -> None:
        self.links.append(link_id)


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

    await ItemPartnerLinkRepository(db).problems(datetime(2026, 1, 1, tzinfo=UTC))

    sql = _sql(db)
    assert "consecutive_failures >" in sql and "last_success_at <" in sql


@pytest.mark.asyncio
async def testDetailUsesSingleRepositoryCall():
    uow = FakeUow()
    partner = MagicMock(id=3)
    uow.partners.get_by_slug = AsyncMock(return_value=partner)
    uow.links.active_for_partner = AsyncMock(return_value=["row"])

    assert await PartnerService(uow, RecordingQueue()).detail("shop") == (partner, ["row"])
    uow.links.active_for_partner.assert_awaited_once_with(3)


@pytest.mark.asyncio
async def testDetailRaisesNotFoundForUnknownSlug():
    with pytest.raises(NotFoundError):
        await PartnerService(FakeUow(), RecordingQueue()).detail("nope")


@pytest.mark.asyncio
async def testCreateRejectsDuplicateSlug():
    uow = FakeUow()
    uow.partners.get_by_slug = AsyncMock(return_value=MagicMock())

    with pytest.raises(ConflictError):
        await PartnerService(uow, RecordingQueue()).create("Rozetka", None)
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testCreateLinkCommitsThenQueuesScrape():
    uow = FakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(id=2, name="Shop", slug="shop"))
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
    uow = FakeUow()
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
    uow = FakeUow()
    link = MagicMock(id=9, partner_url="https://shop.com/old", is_active=True)
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(id=2, name="Shop", slug="shop"))
    queue = RecordingQueue()

    await PartnerService(uow, queue).update_link(9, new_url, "A1")

    assert queue.links == expected
    assert link.partner_article == "A1"


@pytest.mark.asyncio
async def testDeleteLinkAlsoRemovesItsPrice():
    uow = FakeUow()
    link = MagicMock(item_id=1, partner_id=2)
    price = MagicMock()
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.prices.get_by_item_and_partner = AsyncMock(return_value=price)

    await PartnerService(uow, RecordingQueue()).delete_link(5)

    uow.prices.remove.assert_awaited_once_with(price)
    uow.links.remove.assert_awaited_once_with(link)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testDeleteLinkKeepsPriceSharedWithAnotherLink():
    uow = FakeUow()
    link = MagicMock(id=5, item_id=1, partner_id=2)
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.links.get_by_item_and_partner = AsyncMock(return_value=[link, MagicMock(id=6)])

    await PartnerService(uow, RecordingQueue()).delete_link(5)

    uow.prices.remove.assert_not_awaited()
    uow.links.remove.assert_awaited_once_with(link)


@pytest.mark.asyncio
async def testRenameToTakenSlugIsConflict():
    uow = FakeUow()
    partner = MagicMock(id=1)
    partner.name = "Wo"
    uow.partners.get_by_id = AsyncMock(return_value=partner)
    uow.partners.get_by_slug = AsyncMock(return_value=MagicMock(id=2))

    with pytest.raises(ConflictError):
        await PartnerService(uow, RecordingQueue()).update(1, {"name": "Rozetka"})
    assert partner.name == "Wo"
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testRenameKeepingOwnSlugIsAllowed():
    uow = FakeUow()
    partner = MagicMock(id=1)
    uow.partners.get_by_id = AsyncMock(return_value=partner)
    uow.partners.get_by_slug = AsyncMock(return_value=partner)

    await PartnerService(uow, RecordingQueue()).update(1, {"name": "ROZETKA"})

    assert partner.slug == "rozetka"
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testCreateLinkRejectsArticleTakenByAnotherUrl():
    uow = FakeUow()
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(id=2, name="Shop", slug="shop"))
    uow.items.get_by_id = AsyncMock(return_value=MagicMock(article="ART"))
    uow.links.find_by_article = AsyncMock(return_value=MagicMock(id=7))
    queue = RecordingQueue()

    with pytest.raises(ConflictError):
        await PartnerService(uow, queue).create_link(2, 1, "https://shop.com/other", None)
    uow.links.find_by_article.assert_awaited_once_with(1, 2, "ART")
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("owner_id, conflict", [(9, False), (10, True)])
async def testUpdateLinkArticleChecksOtherLinksOnly(owner_id, conflict):
    uow = FakeUow()
    link = MagicMock(id=9, item_id=1, partner_id=2, partner_url="u", partner_article="OLD")
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.links.find_by_article = AsyncMock(return_value=MagicMock(id=owner_id))
    service = PartnerService(uow, RecordingQueue())

    if conflict:
        with pytest.raises(ConflictError):
            await service.update_link(9, None, "NEW")
        assert link.partner_article == "OLD"
    else:
        await service.update_link(9, None, "NEW")
        assert link.partner_article == "NEW"


@pytest.mark.asyncio
async def testQueueScrapeQueuesEveryActiveLinkAndLogsTask():
    uow = FakeUow()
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
