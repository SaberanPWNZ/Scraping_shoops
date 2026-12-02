from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.api.error_handlers import register_error_handlers
from app.infrastructure.repositories.item_price_repository import ItemPriceRepository
from app.infrastructure.repositories.partner_link_repository import ItemPartnerLinkRepository
from app.services.errors import ConflictError, NotFoundError
from app.services.partner_service import PartnerService
from tests.fakes import FakeUow
from tests.test_partner_service import RecordingQueue


def _compiled(db):
    query = db.execute.await_args.args[0]
    return " ".join(str(query.compile(dialect=postgresql.dialect())).split())


def _link(link_id=7, url="https://shop.ua/b/"):
    return SimpleNamespace(
        id=link_id, item_id=1, partner_id=2, partner_url=url, partner_article="B", is_active=True
    )


@pytest.mark.asyncio
async def testUpdateLinkRejectsUrlOfAnotherLinkOfSameItemAndPartner():
    uow = FakeUow()
    link = _link()
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.links.find = AsyncMock(return_value=_link(link_id=3, url="https://shop.ua/a/"))
    queue = RecordingQueue()

    with pytest.raises(ConflictError):
        await PartnerService(uow, queue).update_link(7, "https://shop.ua/a/", None)

    assert link.partner_url == "https://shop.ua/b/"
    uow.links.find.assert_awaited_once_with(1, 2, "https://shop.ua/a/")
    uow.commit.assert_not_awaited()
    assert queue.links == []


@pytest.mark.asyncio
async def testUpdateLinkToFreeUrlRequeuesAndSameUrlSkipsLookup():
    uow = FakeUow()
    link = _link()
    uow.links.get_by_id = AsyncMock(return_value=link)
    uow.partners.get_by_id = AsyncMock(return_value=SimpleNamespace(id=2, name="Shop", slug="shop"))
    queue = RecordingQueue()
    service = PartnerService(uow, queue)

    await service.update_link(7, "https://shop.ua/b/", None)
    uow.links.find.assert_not_awaited()

    await service.update_link(7, "https://shop.ua/c/", None)
    assert link.partner_url == "https://shop.ua/c/"
    assert queue.links == [7]


@pytest.mark.asyncio
async def testFindLinkToleratesDuplicateRowsAlreadyInDatabase():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=MagicMock())
    await ItemPartnerLinkRepository(db).find(1, 2, "https://shop.ua/a/")

    sql = _compiled(db)
    assert "ORDER BY items_itempartnerlink.id" in sql and "LIMIT" in sql


@pytest.mark.asyncio
async def testPriceUpsertIsSingleAtomicStatement():
    db = AsyncMock()
    await ItemPriceRepository(db).upsert(1, 2, Decimal("95"), True)

    db.execute.assert_awaited_once()
    sql = _compiled(db)
    assert "INSERT INTO items_itemprice" in sql
    assert "ON CONFLICT (item_id, partner_id) DO UPDATE SET" in sql
    assert " price =" in sql.split("DO UPDATE SET")[1]


@pytest.mark.asyncio
async def testPriceUpsertWithoutPriceKeepsStoredPrice():
    db = AsyncMock()
    await ItemPriceRepository(db).upsert(1, 2, None, False)

    query = db.execute.await_args.args[0]
    params = query.compile(dialect=postgresql.dialect()).params
    update_clause = str(query.compile(dialect=postgresql.dialect())).split("DO UPDATE SET")[1]
    assert " price =" not in update_clause
    assert params["price"] == Decimal("0")


def _appRaising(exc):
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    async def boom():
        raise exc

    return TestClient(app, raise_server_exceptions=False)


def testIntegrityErrorBecomesConflictWithoutLeakingSql():
    exc = IntegrityError("INSERT INTO checker_partner ...", {}, Exception("duplicate key"))

    response = _appRaising(exc).get("/boom")

    assert response.status_code == 409
    assert response.json() == {"detail": "Conflicts with existing data"}


def testServiceErrorsKeepTheirStatus():
    assert _appRaising(NotFoundError("Item not found")).get("/boom").status_code == 404
