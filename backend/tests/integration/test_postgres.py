import asyncio
import io
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash
from app.domain.models.audit_log import AuditLog
from app.domain.models.item import (
    Item,
    ItemPartnerLink,
    ItemPrice,
    ItemPriceHistory,
    ItemRrpHistory,
    ScrapingTask,
)
from app.domain.models.partner import Partner, PartnerDomain
from app.domain.models.subscription import Subscription
from app.domain.models.user import User
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.audit_service import AuditService
from app.services.catalog_drafts import SourceDraft
from app.services.catalog_service import CatalogService
from app.services.link_scrape_service import LinkScrapeService
from app.services.notifications.bus import EventBus
from app.services.price_history_service import PriceHistoryMaintenance
from app.services.task_maintenance import TaskMaintenance

pytestmark = pytest.mark.skipif(
    os.environ.get("INTEGRATION_DB") != "1",
    reason="needs a migrated Postgres: set INTEGRATION_DB=1",
)


async def _seed(factory):
    async with factory() as s:
        admin = User(
            email="root@pp-review.com.ua",
            password=get_password_hash("Str0ngPass!"),
            is_active=True,
            is_approved=True,
            is_staff=True,
            is_superuser=True,
        )
        partner = Partner(name="Rozetka", slug="rozetka")
        item = Item(name="Wacom One", article="CTL-1", rrp_price=Decimal("100"))
        s.add_all([admin, partner, item])
        await s.flush()
        links = [
            ItemPartnerLink(
                item_id=item.id,
                partner_id=partner.id,
                partner_article=article,
                partner_url=f"https://rozetka.com.ua/{article}/",
            )
            for article in ("A", "B")
        ]
        s.add_all(links)
        await s.commit()
        return SimpleNamespace(admin=admin, partner=partner, item=item, links=links)


async def _count(factory, model):
    async with factory() as s:
        return (await s.execute(select(func.count()).select_from(model))).scalar_one()


class SlowScraper:
    last_failure = None
    last_page = None

    async def scrape(self, url):
        await asyncio.sleep(0.2)
        return SimpleNamespace(
            price=95.0,
            availability="in_stock",
            raw_data={},
            title="Wacom",
            article=None,
            rrp_price=None,
            ean=None,
            image_url=None,
            description=None,
            warranty=None,
        )


async def testConcurrentWorkersWriteFirstPriceOnce(sessionFactory):
    data = await _seed(sessionFactory)
    service = LinkScrapeService(EventBus(), scraper_factory=SlowScraper)

    await asyncio.gather(*[service.run(link.id) for link in data.links])

    assert await _count(sessionFactory, ItemPrice) == 1


async def testConcurrentSheetImportsCreateEachArticleOnce(sessionFactory):
    async with UnitOfWork() as uow:
        source = await CatalogService(uow).create(
            "Wacom",
            SourceDraft(
                sheet_id="1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-abcd",
                column_map={"article": "Артикул", "name": "Назва"},
            ),
        )
        source_id = source.id

    async def importOnce(delay):
        async def fetch(*_):
            await asyncio.sleep(delay)
            return [["Артикул", "Назва"], ["NEW-1", "Tablet"], ["NEW-2", "Pen"]]

        async with UnitOfWork() as uow:
            service = CatalogService(uow, fetch_table=fetch)
            return await service.import_source(await service.get(source_id))

    results = await asyncio.gather(*[importOnce(0.05 * n) for n in range(4)])

    assert sorted(r.created for r in results) == [0, 0, 0, 2]
    assert await _count(sessionFactory, Item) == 2


async def testCatalogSourceSequenceMarksBootstrapDone(sessionFactory):
    async with UnitOfWork() as uow:
        assert await uow.catalog_sources.ever_created() is False
        source = await CatalogService(uow).create(
            "X",
            SourceDraft(
                sheet_id="1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-abcd",
                column_map={"article": "A", "name": "B"},
            ),
        )
        await CatalogService(uow).delete(source.id)
        assert await uow.catalog_sources.ever_created() is True


async def testMissingFlagAndWholesaleSurviveRoundTrip(sessionFactory):
    sheet = [["Артикул", "Назва", "Партнер"], ["KEEP-1", "Kept", "1 000"], ["GONE-1", "Gone", ""]]

    async def fetch(*_):
        return [list(r) for r in sheet]

    async with UnitOfWork() as uow:
        service = CatalogService(uow, fetch_table=fetch)
        source = await service.create(
            "S",
            SourceDraft(
                sheet_id="1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-abcd",
                column_map={"article": "Артикул", "name": "Назва", "wholesale_price": "Партнер"},
            ),
        )
        await service.import_source(source)
        del sheet[2]
        outcome = await service.import_source(await service.get(source.id))

    assert outcome.missing == 1
    async with sessionFactory() as s:
        items = {i.article: i for i in (await s.execute(select(Item))).scalars()}
    assert items["KEEP-1"].wholesale_price == Decimal("1000")
    assert items["KEEP-1"].missing_from_source_at is None
    assert items["GONE-1"].missing_from_source_at is not None


async def testFindLinkSurvivesDuplicateUrls(sessionFactory):
    data = await _seed(sessionFactory)
    async with sessionFactory() as s:
        s.add(
            ItemPartnerLink(
                item_id=data.item.id,
                partner_id=data.partner.id,
                partner_article="C",
                partner_url=data.links[0].partner_url,
            )
        )
        await s.commit()

    async with UnitOfWork() as uow:
        found = await uow.links.find(data.item.id, data.partner.id, data.links[0].partner_url)

    assert found.id == data.links[0].id


async def testEveryReadEndpointAnswersWithoutServerError(sessionFactory):
    pytest.importorskip("prometheus_fastapi_instrumentator")
    import httpx
    from fastapi.routing import iter_route_contexts

    from app.main import app

    data = await _seed(sessionFactory)
    headers = {"Authorization": "Bearer " + create_access_token({"sub": str(data.admin.id)})}
    paths = [
        route.path.replace("{item_id}", str(data.item.id))
        .replace("{slug}", "rozetka")
        .replace("{partner_id}", str(data.partner.id))
        for route in iter_route_contexts(app.routes)
        if "GET" in (route.methods or set())
        and route.path.startswith("/api/v1")
        and "progress" not in route.path
        and not any(p in route.path for p in ("{user_id}", "{task_id}"))
    ]
    transport = httpx.ASGITransport(app=app, client=("203.0.113.5", 1))

    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        failures = {}
        for path in paths:
            response = await client.get(path, headers=headers, params={"name": "wacom"})
            if response.status_code >= 500:
                failures[path] = response.status_code

    assert len(paths) > 20
    assert failures == {}


async def testConcurrentCreatesKeepOneItemPerArticle(sessionFactory):
    from app.schemas.item import ItemCreate
    from app.services.errors import ConflictError
    from app.services.item_service import ItemService

    async def create(article):
        async with UnitOfWork() as uow:
            service = ItemService(uow, queue=None, progress=None)
            return await service.create(ItemCreate(name="Tablet", article=article))

    results = await asyncio.gather(
        *[create(a) for a in ("CTL-9", " ctl-9", "Ctl-9 ")], return_exceptions=True
    )

    errors = [r for r in results if isinstance(r, Exception)]
    assert len(errors) == 2
    assert all(isinstance(e, (ConflictError, IntegrityError)) for e in errors)
    assert await _count(sessionFactory, Item) == 1


@pytest.mark.asyncio
async def testCompactKeepsChangesAndOneRecordPerDay(sessionFactory):
    seeded = await _seed(sessionFactory)
    day = datetime(2026, 11, 1, 8, tzinfo=UTC)
    rows = [
        (day, "100", True),
        (day + timedelta(hours=1), "100", True),
        (day + timedelta(hours=2), "90", True),
        (day + timedelta(hours=3), "90", True),
        (day + timedelta(hours=4), "90", False),
        (day + timedelta(days=1), "90", False),
        (day + timedelta(days=1, hours=1), "90", False),
    ]
    async with sessionFactory() as s:
        s.add_all(
            ItemPriceHistory(
                item_id=seeded.item.id,
                partner_id=seeded.partner.id,
                price=Decimal(price),
                is_available=available,
                recorded_at=at,
            )
            for at, price, available in rows
        )
        await s.commit()

    assert await PriceHistoryMaintenance().compact() == 3

    async with sessionFactory() as s:
        kept = (
            (
                await s.execute(
                    select(ItemPriceHistory.recorded_at).order_by(ItemPriceHistory.recorded_at)
                )
            )
            .scalars()
            .all()
        )
    assert kept == [rows[0][0], rows[2][0], rows[4][0], rows[5][0]]


@pytest.mark.asyncio
async def testPurgeDropsOnlyExpiredHistory(sessionFactory, monkeypatch):
    seeded = await _seed(sessionFactory)
    now = datetime.now(UTC)
    async with sessionFactory() as s:
        s.add_all(
            ItemPriceHistory(
                item_id=seeded.item.id,
                partner_id=seeded.partner.id,
                price=Decimal("100"),
                recorded_at=at,
            )
            for at in (now - timedelta(days=40), now - timedelta(days=5))
        )
        await s.commit()
    monkeypatch.setattr(settings, "PRICE_HISTORY_RETENTION_DAYS", 30)

    assert await PriceHistoryMaintenance().purge_expired() == 1
    assert await _count(sessionFactory, ItemPriceHistory) == 1


@pytest.mark.asyncio
async def testOnlyLongRunningUnfinishedTasksAreClosed(sessionFactory, monkeypatch):
    now = datetime.now(UTC)
    old, fresh = now - timedelta(hours=2), now - timedelta(minutes=5)
    async with sessionFactory() as s:
        s.add_all(
            ScrapingTask(name=name, url="all", status=status, created_at=created_at)
            for name, status, created_at in (
                ("stuck", "running", old),
                ("lost", "pending", old),
                ("done", "completed", old),
                ("fresh", "running", fresh),
            )
        )
        await s.commit()
    monkeypatch.setattr(settings, "STALE_TASK_MINUTES", 60)

    assert await TaskMaintenance().close_stale() == 2

    async with sessionFactory() as s:
        rows = (await s.execute(select(ScrapingTask.name, ScrapingTask.status))).all()
    assert dict(rows) == {
        "stuck": "failed",
        "lost": "failed",
        "done": "completed",
        "fresh": "running",
    }


@pytest.mark.asyncio
async def testAuditPurgeKeepsRecentEntries(sessionFactory, monkeypatch):
    now = datetime.now(UTC)
    async with sessionFactory() as s:
        s.add_all(
            AuditLog(
                method="POST", path="/api/v1/items", status_code=201, action=action, created_at=at
            )
            for action, at in (("old", now - timedelta(days=100)), ("new", now - timedelta(days=1)))
        )
        await s.commit()
    monkeypatch.setattr(settings, "AUDIT_LOG_RETENTION_DAYS", 90)

    async with UnitOfWork() as uow:
        assert await AuditService(uow).purge_expired() == 1

    async with sessionFactory() as s:
        assert (await s.execute(select(AuditLog.action))).scalars().all() == ["new"]


async def _api(data):
    pytest.importorskip("prometheus_fastapi_instrumentator")
    import httpx

    from app.main import app

    headers = {"Authorization": "Bearer " + create_access_token({"sub": str(data.admin.id)})}
    transport = httpx.ASGITransport(app=app, client=("203.0.113.5", 1))
    return httpx.AsyncClient(transport=transport, base_url="http://t/api/v1", headers=headers)


@pytest.mark.asyncio
async def testPartnerDomainRepositoryOnPostgres(sessionFactory):
    data = await _seed(sessionFactory)
    async with sessionFactory() as s:
        moyo = Partner(name="Moyo", slug="moyo")
        s.add(moyo)
        await s.commit()

    async with UnitOfWork() as uow:
        await uow.partner_domains.ensure(data.partner.id, "rozetka.com.ua")
        await uow.partner_domains.ensure(moyo.id, "rozetka.com.ua")
        await uow.partner_domains.ensure(moyo.id, "m.rozetka.com.ua")
        await uow.commit()

    async with UnitOfWork() as uow:
        assert (await uow.partner_domains.owner_of(["rozetka.com.ua"])).partner.name == "Rozetka"
        specific = await uow.partner_domains.owner_of(["m.rozetka.com.ua", "rozetka.com.ua"])
        assert specific.partner.name == "Moyo"
        await uow.partners.remove(await uow.partners.get_by_id(moyo.id))
        await uow.commit()

    assert await _count(sessionFactory, PartnerDomain) == 1


@pytest.mark.asyncio
async def testLinkDomainRulesThroughApi(sessionFactory):
    data = await _seed(sessionFactory)
    async with sessionFactory() as s:
        stylus = Partner(name="STYLUS", slug="stylus")
        s.add(stylus)
        await s.commit()

    async with await _api(data) as client:
        foreign = await client.post(
            f"/partners/{stylus.id}/links",
            json={"item_id": data.item.id, "partner_url": "https://stls.store/uk/p1/"},
        )
        assert foreign.status_code == 422
        assert "налаштуваннях магазину" in foreign.json()["detail"]

        added = await client.post(f"/partners/{stylus.id}/domains", json={"domain": "stls.store"})
        assert added.status_code == 201
        duplicate = await client.post(
            f"/partners/{data.partner.id}/domains", json={"domain": "https://www.stls.store/"}
        )
        assert duplicate.status_code == 409

        with patch("app.tasks.queue.CeleryScrapeQueue.link"):
            ok = await client.post(
                f"/partners/{stylus.id}/links",
                json={"item_id": data.item.id, "partner_url": "https://stls.store/uk/p1/"},
            )
            assert ok.status_code == 201
            by_name = await client.post(
                f"/partners/{data.partner.id}/links",
                json={"item_id": data.item.id, "partner_url": "https://rozetka.com.ua/new/"},
            )
            assert by_name.status_code == 201
            wrong = await client.post(
                f"/partners/{data.partner.id}/links",
                json={"item_id": data.item.id, "partner_url": "https://stls.store/uk/p2/"},
            )
            assert wrong.status_code == 422
            assert "STYLUS" in wrong.json()["detail"]

        resolved = await client.get("/partners/resolve", params={"url": "https://m.stls.store/x"})
        assert resolved.json()["partner"]["slug"] == "stylus"

        domains = (await client.get(f"/partners/{data.partner.id}/domains")).json()
        assert [d["domain"] for d in domains] == ["rozetka.com.ua"]

        removed = await client.delete(f"/partners/{stylus.id}/domains/{added.json()['id']}")
        assert removed.status_code == 204


@pytest.mark.asyncio
async def testScrapeSamplesAndParserHealthOnPostgres(sessionFactory, monkeypatch):
    import gzip

    from app.domain.models.scrape_sample import ScrapeSample

    data = await _seed(sessionFactory)
    monkeypatch.setattr(settings, "SCRAPE_SAMPLES_PER_SHOP", 2)
    async with sessionFactory() as s:
        link = await s.get(ItemPartnerLink, data.links[0].id)
        link.consecutive_failures, link.last_failure_kind = 2, "parse"
        await s.commit()

    async with UnitOfWork() as uow:
        assert await uow.links.parser_health(data.partner.id) == (2, 1)
        for n in range(3):
            uow.scrape_samples.add(
                ScrapeSample(
                    partner_id=data.partner.id,
                    link_id=data.links[0].id,
                    url="https://rozetka.com.ua/A/",
                    reason="не розпізнано",
                    page_gz=gzip.compress(f"<html>{n}</html>".encode()),
                    page_size=14,
                )
            )
            await uow.commit()
        await uow.scrape_samples.prune(data.partner.id, settings.SCRAPE_SAMPLES_PER_SHOP)
        await uow.commit()
        assert await uow.scrape_samples.latest_at(data.partner.id) is not None

    assert await _count(sessionFactory, ScrapeSample) == 2

    async with await _api(data) as client:
        listed = (await client.get("/partners/scrape-samples")).json()
        assert [row["partner_slug"] for row in listed] == ["rozetka", "rozetka"]
        newest = await client.get(f"/partners/scrape-samples/{listed[0]['id']}/download")
        assert newest.status_code == 200
        assert newest.content == b"<html>2</html>"
        assert newest.headers["content-type"] == "application/octet-stream"
        assert newest.headers["x-content-type-options"] == "nosniff"
        assert newest.headers["content-disposition"].startswith('attachment; filename="rozetka-')
        assert (await client.get("/partners/scrape-samples/999999/download")).status_code == 404

    async with sessionFactory() as s:
        admin = await s.get(User, data.admin.id)
        admin.is_staff = admin.is_superuser = False
        await s.commit()
    async with await _api(data) as client:
        assert (await client.get("/partners/scrape-samples")).status_code == 403


@pytest.mark.asyncio
async def testFileSourceRoundTripThroughApi(sessionFactory, monkeypatch):
    csv_price = "Артикул;Назва;РРЦ;Партнер\nFILE-1;Wacom One 13;13 999;11 000\n".encode("cp1251")
    data = await _seed(sessionFactory)

    async with await _api(data) as client:
        inspected = await client.post(
            "/catalog/inspect-file", files={"file": ("price.csv", csv_price, "text/csv")}
        )
        assert inspected.status_code == 200
        mapping = inspected.json()["column_map"]
        assert mapping["rrp_price"] == "РРЦ" and mapping["wholesale_price"] == "Партнер"

        created = await client.post(
            "/catalog/sources",
            json={"name": "Прайс файлом", "kind": "file", "brand": "Wacom", "column_map": mapping},
        )
        assert created.status_code == 201
        source = created.json()
        assert (source["kind"], source["sheet_id"], source["file_name"]) == ("file", "", None)

        scheduled = await client.post(f"/catalog/sources/{source['id']}/import")
        assert scheduled.status_code == 422

        uploaded = await client.post(
            f"/catalog/sources/{source['id']}/upload",
            files={"file": ("грудень.csv", csv_price, "text/csv")},
        )
        assert uploaded.status_code == 200 and uploaded.json()["created"] == 1

        monkeypatch.setattr(settings, "CATALOG_UPLOAD_MAX_MB", 0)
        too_big = await client.post(
            f"/catalog/sources/{source['id']}/upload",
            files={"file": ("big.csv", csv_price, "text/csv")},
        )
        assert too_big.status_code == 413

        listed = {s["id"]: s for s in (await client.get("/catalog/sources")).json()}
        assert listed[source["id"]]["file_name"] == "грудень.csv"

    async with sessionFactory() as s:
        item = (await s.execute(select(Item).where(Item.article == "FILE-1"))).scalar_one()
        assert (item.rrp_price, item.wholesale_price) == (Decimal("13999"), Decimal("11000"))
        assert item.catalog_source_id == source["id"]


async def testPriceHistoryStartsWithThePriceInForceAtPeriodStart(sessionFactory):
    seeded = await _seed(sessionFactory)
    other = Partner(name="Foxtrot", slug="foxtrot")
    now = datetime.now(UTC)
    async with sessionFactory() as s:
        s.add(other)
        await s.flush()
        rows = [
            (seeded.partner.id, now - timedelta(days=50), "120"),
            (seeded.partner.id, now - timedelta(days=40), "110"),
            (seeded.partner.id, now - timedelta(days=10), "95"),
            (other.id, now - timedelta(days=5), "130"),
        ]
        s.add_all(
            ItemPriceHistory(
                item_id=seeded.item.id, partner_id=pid, price=Decimal(p), recorded_at=at
            )
            for pid, at, p in rows
        )
        await s.commit()

    async with await _api(seeded) as client:
        response = await client.get(f"/items/{seeded.item.id}/price-history?days=30")

    assert response.status_code == 200
    points = [(p["partner_name"], p["price"]) for p in response.json()]
    assert points == [("Rozetka", 110.0), ("Rozetka", 95.0), ("Foxtrot", 130.0)]
    opening = datetime.fromisoformat(response.json()[0]["recorded_at"])
    assert abs((opening - (now - timedelta(days=30))).total_seconds()) < 60


async def testRrpHistoryThroughApi(sessionFactory):
    seeded = await _seed(sessionFactory)
    async with sessionFactory() as s:
        item = Item(name="Pen", article="RRP-API", rrp_price=Decimal("100"))
        s.add(item)
        await s.commit()
        item.rrp_price = Decimal("120.50")
        await s.commit()

    async with await _api(seeded) as client:
        response = await client.get(f"/items/{item.id}/rrp-history")
        missing = await client.get("/items/999999/rrp-history")

    assert response.status_code == 200
    assert [p["rrp_price"] for p in response.json()] == [100.0, 120.5]
    assert response.json()[0]["valid_from"].startswith("1970-01-01")
    assert missing.status_code == 404


async def testPartnerReportAndXlsxThroughApi(sessionFactory):
    from openpyxl import load_workbook

    seeded = await _seed(sessionFactory)
    now = datetime.now(UTC)
    async with sessionFactory() as s:
        partner = Partner(name="Епіцентр", slug="епіцентр")
        cheap = Item(name="Wacom Two", article="CTL-2", rrp_price=Decimal("200"))
        s.add_all([partner, cheap])
        await s.flush()
        for item, price in ((seeded.item, "100"), (cheap, "150")):
            s.add(
                ItemPartnerLink(
                    item_id=item.id,
                    partner_id=partner.id,
                    partner_article=item.article,
                    partner_url=f"https://epicentrk.ua/{item.article}/",
                )
            )
            s.add(
                ItemPrice(
                    item_id=item.id, partner_id=partner.id, price=Decimal(price), is_available=True
                )
            )
        s.add_all(
            ItemPriceHistory(
                item_id=item.id,
                partner_id=partner.id,
                price=Decimal(price),
                recorded_at=at,
            )
            for item, price, at in (
                (cheap, "150", now - timedelta(days=8)),
                (cheap, "150", now),
                (seeded.item, "100", now),
                (seeded.item, "90", now - timedelta(days=400)),
            )
        )
        await s.commit()

    async with await _api(seeded) as client:
        report = await client.get("/partners/епіцентр/report?weeks=4")
        xlsx = await client.get("/partners/епіцентр/report/xlsx?weeks=4")
        csv = await client.get("/partners/епіцентр/csv")
        missing = await client.get("/partners/nope/report")

    assert report.status_code == 200, report.text
    body = report.json()
    assert (body["links"], body["in_stock"], body["below_rrp"], body["at_rrp"]) == (2, 2, 1, 1)
    assert body["avg_deviation_pct"] == -12.5
    assert [d["name"] for d in body["dumping"]] == ["Wacom Two"]
    assert len(body["weeks"]) == 4
    assert body["weeks"][-1]["observed"] == 2 and body["weeks"][-1]["below_rrp"] == 1
    assert sum(w["observed"] for w in body["weeks"]) == 3
    violations = [(v["name"], v["min_price"], v["ended_at"] is None) for v in body["violations"]]
    assert violations == [("Wacom Two", 150.0, True), ("Wacom One", 90.0, False)]
    assert body["violations"][1]["started_at"].startswith(str((now - timedelta(days=400)).date()))

    assert xlsx.status_code == 200
    assert "filename*=UTF-8''%D0%B5" in xlsx.headers["content-disposition"]
    assert load_workbook(io.BytesIO(xlsx.content)).sheetnames == [
        "Зведення",
        "Нижче РРЦ",
        "Динаміка",
        "Історія порушень",
    ]
    assert csv.status_code == 200
    assert missing.status_code == 404


async def testRefreshPicksOnlyLinksThatAreDue(sessionFactory):
    now = datetime.now(UTC)
    week_ago, hour_ago, hours_ago = (
        now - timedelta(days=8),
        now - timedelta(hours=1),
        now - timedelta(hours=3),
    )
    async with sessionFactory() as s:
        partner = Partner(name="Rozetka", slug="rozetka")
        cheap = Item(name="Cheap", article="C-1", rrp_price=Decimal("100"))
        item = Item(name="Stable", article="S-1", rrp_price=Decimal("100"))
        s.add_all([partner, cheap, item])
        await s.flush()

        def link(article, target=item, **state):
            return ItemPartnerLink(
                item_id=target.id,
                partner_id=partner.id,
                partner_article=article,
                partner_url=f"https://rozetka.com.ua/{article}/",
                **state,
            )

        stable = {"last_attempt_at": hour_ago, "last_change_at": week_ago}
        s.add_all(
            [
                link("stable-recent", **stable),
                link("stable-old", last_attempt_at=hours_ago, last_change_at=week_ago),
                link("changed", last_attempt_at=hour_ago, last_change_at=now - timedelta(days=1)),
                link("failing", consecutive_failures=1, **stable),
                link("new"),
                link("below-rrp", target=cheap, **stable),
                link("inactive", is_active=False),
                ItemPrice(item_id=cheap.id, partner_id=partner.id, price=Decimal("90")),
            ]
        )
        await s.commit()

    async with UnitOfWork() as uow:
        rows = await uow.links.due_ids_and_urls(
            changed_since=now - timedelta(days=7), attempted_before=now - timedelta(hours=2)
        )

    due = {url.rstrip("/").rsplit("/", 1)[1] for _, url in rows}
    assert due == {"stable-old", "changed", "failing", "new", "below-rrp"}


async def testItemListPagesWithoutGapsOrRepeats(sessionFactory):
    async with sessionFactory() as s:
        s.add_all([Item(name="Same name", article=f"S-{n}") for n in range(5)])
        await s.commit()

    async with UnitOfWork() as uow:
        pages = [await uow.items.list_with_prices_and_links(skip, 2) for skip in (0, 2, 4)]

    assert [len(page) for page in pages] == [2, 2, 1]
    assert len({item.id for page in pages for item in page}) == 5


async def testEveryRrpChangeIsRemembered(sessionFactory):
    async with sessionFactory() as s:
        item = Item(name="Pen", article="RRP-1", rrp_price=Decimal("100"))
        plain = Item(name="No RRP", article="RRP-2")
        s.add_all([item, plain])
        await s.commit()
        item.rrp_price = Decimal("100.00")
        await s.commit()
        item.rrp_price = Decimal("120")
        plain.name = "Still no RRP"
        await s.commit()
        item.rrp_price = None
        await s.commit()
        rows = (
            await s.execute(
                select(
                    ItemRrpHistory.item_id, ItemRrpHistory.rrp_price, ItemRrpHistory.valid_from
                ).order_by(ItemRrpHistory.id)
            )
        ).all()

    assert [(r.item_id, r.rrp_price) for r in rows] == [
        (item.id, Decimal("100")),
        (item.id, Decimal("120")),
        (item.id, None),
    ]
    assert rows[0].valid_from.year == 1970
    assert rows[1].valid_from.year > 2000


async def testWeeklyBreachesCompareWithTheRrpOfTheirTime(sessionFactory):
    now = datetime.now(UTC)
    async with sessionFactory() as s:
        partner = Partner(name="Rozetka", slug="rozetka")
        item = Item(name="Pen", article="RRP-3", rrp_price=Decimal("100"))
        s.add_all([partner, item])
        await s.flush()
        s.add_all(
            [
                ItemRrpHistory(item_id=item.id, rrp_price=Decimal("80"), valid_from=now),
                ItemPriceHistory(
                    item_id=item.id,
                    partner_id=partner.id,
                    price=Decimal("90"),
                    recorded_at=now - timedelta(days=7),
                ),
                ItemPriceHistory(
                    item_id=item.id, partner_id=partner.id, price=Decimal("90"), recorded_at=now
                ),
            ]
        )
        await s.commit()

    async with UnitOfWork() as uow:
        weeks = await uow.item_history.weekly_rrp_breaches(partner.id, now - timedelta(days=14))

    assert [(observed, below) for _, observed, below in weeks] == [(1, 1), (1, 0)]


class PageScraper(SlowScraper):
    last_page = "<html>95 ₴</html>"


async def testPageBelowRrpIsKeptAndLinkedFromTheReport(sessionFactory):
    from app.domain.models.price_evidence import PriceEvidence

    data = await _seed(sessionFactory)
    service = LinkScrapeService(EventBus(), scraper_factory=PageScraper)
    for _ in range(2):
        await service.run(data.links[0].id)

    assert await _count(sessionFactory, PriceEvidence) == 1

    async with await _api(data) as client:
        report = (await client.get("/partners/rozetka/report?weeks=4")).json()
        [violation] = report["violations"]
        page = await client.get(f"/partners/evidence/{violation['evidence_id']}/download")
        missing = await client.get("/partners/evidence/999999/download")

    assert violation["min_price"] == 95.0 and violation["ended_at"] is None
    assert page.status_code == 200
    assert page.content == "<html>95 ₴</html>".encode()
    assert page.headers["content-disposition"].startswith('attachment; filename="rozetka-CTL-1-')
    assert missing.status_code == 404

    async with UnitOfWork() as uow:
        assert await uow.evidence.purge_before(datetime.now(UTC) + timedelta(seconds=1)) == 1
        await uow.commit()


async def testSubscriptionsThroughApiAndTheirRecipients(sessionFactory):
    seeded = await _seed(sessionFactory)
    async with sessionFactory() as s:
        admin = await s.get(User, seeded.admin.id)
        admin.telegram_id = "111"
        others = [
            User(email=f"u{i}@pp-review.com.ua", password="x", is_active=True, is_approved=True)
            for i in range(3)
        ]
        others[0].telegram_id = "222"
        others[1].telegram_id = ""
        others[2].telegram_id = "333"
        others[2].is_approved = False
        s.add_all(others)
        await s.flush()
        s.add_all(
            Subscription(user_id=u.id, partner_id=seeded.partner.id, only_rrp=True) for u in others
        )
        await s.commit()

    async with await _api(seeded) as client:
        first = await client.put("/subscriptions/", json={"item_id": seeded.item.id})
        again = await client.put(
            "/subscriptions/", json={"item_id": seeded.item.id, "only_rrp": True}
        )
        await client.put("/subscriptions/", json={"partner_id": seeded.partner.id})
        both = await client.put(
            "/subscriptions/", json={"item_id": seeded.item.id, "partner_id": 1}
        )
        listed = (await client.get("/subscriptions/")).json()
        async with UnitOfWork() as uow:
            on_price = await uow.subscriptions.recipients(seeded.item.id, seeded.partner.id, False)
            on_rrp = await uow.subscriptions.recipients(seeded.item.id, seeded.partner.id, True)
        removed = await client.delete(f"/subscriptions/{first.json()['id']}")
        foreign = await client.delete(f"/subscriptions/{first.json()['id'] + 100}")
        left = (await client.get("/subscriptions/")).json()

    assert first.status_code == 200
    assert again.json()["id"] == first.json()["id"] and again.json()["only_rrp"] is True
    assert both.status_code == 422
    assert [(r["item_name"], r["partner_name"]) for r in listed] == [
        (None, "Rozetka"),
        ("Wacom One", None),
    ]
    assert on_price == ["111"]
    assert sorted(on_rrp) == ["111", "222"]
    assert removed.status_code == 204 and foreign.status_code == 404
    assert [r["partner_name"] for r in left] == ["Rozetka"]
