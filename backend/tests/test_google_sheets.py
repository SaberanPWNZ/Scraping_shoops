import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.repositories.item_repository import ItemRepository
from app.services.google_sheets_service import (
    GoogleSheetsService,
    build_csv_url,
    parse_csv,
    parse_row,
)
from tests.fakes import FakeUow

BACKEND = Path(__file__).resolve().parents[1]


def _row(article="CTL-4100K-S", name="Wacom Intuos S", **extra):
    return {"Артикул": article, "Назва": name, **extra}


def testCsvUrlPrefersGidOverSheetName():
    assert build_csv_url("ID", "Лист1", "42").endswith("export?format=csv&gid=42")
    assert build_csv_url("ID", "Лист1").endswith("&sheet=Лист1")


def testParseCsvSkipsTitleRow():
    text = "01.11.2026,,\nАртикул,Назва,RRP\nCTL-1,Tablet,100\n"
    assert parse_csv(text) == [{"Артикул": "CTL-1", "Назва": "Tablet", "RRP": "100"}]


def testParseCsvKeepsRealHeader():
    assert parse_csv("Артикул,Назва\nCTL-1,Tablet\n") == [{"Артикул": "CTL-1", "Назва": "Tablet"}]


def testParseRowReadsPriceBrandAndAvailability():
    item = parse_row(_row(**{"RRP(грн)": "3 359,00", "НАЯВНІСТЬ": "у наявності"}), "Wacom")

    assert item.rrp_price == Decimal("3359.00")
    assert item.brand == "Wacom" and item.brand_explicit is True
    assert item.availability == "у наявності"


def testParseRowFallsBackToSheetNameForUnknownBrand():
    item = parse_row(_row(article="XP-123"), "XP-Pen")
    assert item.brand == "XP-Pen" and item.brand_explicit is False


def testParseRowSkipsRowsWithoutArticleOrName():
    assert parse_row(_row(article="")) is None
    assert parse_row(_row(name="  ")) is None


def testParseRowToleratesShortRows():
    row = _row()
    row["EAN"] = None
    assert parse_row(row).ean is None


async def _import(rows, catalog=None):
    uow = FakeUow()
    uow.items.by_articles = AsyncMock(return_value=dict(catalog or {}))
    service = GoogleSheetsService(uow, fetch_rows=AsyncMock(return_value=rows))
    return uow, await service.import_items("SHEET", "Wacom")


@pytest.mark.asyncio
async def testImportCreatesOneItemForArticleRepeatedInSheet():
    rows = [_row(name="First"), _row(name="Second"), _row(article="CTL-6100")]

    uow, result = await _import(rows)

    created = [c.args[0] for c in uow.items.add.call_args_list]
    assert [i.article for i in created] == ["CTL-4100K-S", "CTL-6100"]
    assert created[0].name == "Second"
    assert (result["created"], result["updated"], result["total_rows"]) == (2, 1, 3)
    uow.items.by_articles.assert_awaited_once_with({"CTL-4100K-S", "CTL-6100"})
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testImportUpdatesExistingItemsOnlyWithValuesPresent():
    existing = SimpleNamespace(
        name="Old", rrp_price=Decimal("100"), brand="Wacom", category="Tablets", ean="1", status=""
    )
    for field in ("description", "image_url", "warranty"):
        setattr(existing, field, None)
    rows = [_row(name="New", **{"Наявність": "під замовлення"})]

    uow, result = await _import(rows, {"CTL-4100K-S": existing})

    assert existing.name == "New" and existing.rrp_price == Decimal("100")
    assert existing.category == "Tablets" and existing.status == "під замовлення"
    uow.items.add.assert_not_called()
    assert result["items_updated"] == [{"article": "CTL-4100K-S", "name": "New"}]


@pytest.mark.asyncio
async def testImportCountsSkippedAndBrokenRows():
    broken = MagicMock()
    broken.keys.side_effect = RuntimeError("bad row")

    _, result = await _import([_row(article=""), broken, _row()])

    assert result["skipped"] == 2 and result["created"] == 1
    assert result["errors"] == ["Row 3: bad row"]


@pytest.mark.asyncio
async def testImportWithoutSheetIdFailsBeforeFetching():
    fetch = AsyncMock()
    service = GoogleSheetsService(FakeUow(), fetch_rows=fetch)

    with pytest.raises(ValueError):
        await service.import_items("", "Wacom")
    fetch.assert_not_awaited()


@pytest.mark.asyncio
async def testByArticlesMatchesIgnoringCaseAndSpaces():
    item = SimpleNamespace(id=1, article=" ctl-1 ")
    result = MagicMock()
    result.scalars.return_value.all.return_value = [item]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result)

    assert await ItemRepository(db).by_articles({"CTL-1", "  "}) == {"CTL-1": item}
    sql = str(db.execute.await_args.args[0].compile(compile_kwargs={"literal_binds": True}))
    assert "upper(btrim(items_item.article)) IN ('CTL-1')" in sql
    assert await ItemRepository(db).by_articles({" "}) == {}
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def testImportUpdatesItemWhoseArticleDiffersOnlyInCase():
    existing = SimpleNamespace(article="ctl-6100", name="Old")
    existing_rows = [_row(article="CTL-6100")]

    uow, result = await _import(existing_rows, catalog={"CTL-6100": existing})

    uow.items.add.assert_not_called()
    assert result["updated"] == 1


def testTestsIgnoreCredentialsFromDotEnvInWorkingDirectory(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=real-token\nDEBUG=True\n")
    probe = (
        "import sys; sys.path.insert(0, %r); sys.path.insert(0, %r);"
        "import tests.conftest; from app.core.config import settings as s;"
        "print(repr(s.TELEGRAM_BOT_TOKEN), s.DEBUG)"
    ) % (str(BACKEND), str(BACKEND))
    env = {**os.environ, "LOG_FILE": str(tmp_path / "app.log")}
    env.pop("TELEGRAM_BOT_TOKEN", None)
    env.pop("DEBUG", None)

    out = subprocess.run(
        [sys.executable, "-c", probe], cwd=tmp_path, env=env, capture_output=True, text=True
    )

    assert out.stdout.split() == ["''", "False"], out.stderr


def testSlowapiIsGone():
    requirements = (BACKEND / "requirements.txt").read_text()
    main = (BACKEND / "app" / "main.py").read_text()
    assert "slowapi" not in requirements and "slowapi" not in main


@pytest.mark.asyncio
async def testImportLocksCatalogBeforeReadingIt():
    from app.services.google_sheets_service import CATALOG_IMPORT_LOCK

    calls = []
    uow = FakeUow()
    uow.advisory_lock = AsyncMock(side_effect=lambda key: calls.append(("lock", key)))
    uow.items.by_articles = AsyncMock(side_effect=lambda arts: calls.append(("read",)) or {})
    service = GoogleSheetsService(uow, fetch_rows=AsyncMock(return_value=[_row()]))

    await service.import_items("SHEET", "Wacom")

    assert calls == [("lock", CATALOG_IMPORT_LOCK), ("read",)]
