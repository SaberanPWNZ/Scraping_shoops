import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.config import settings
from app.domain.catalog_import import (
    MappingError,
    column_ref,
    detect_header_line,
    detect_mapping,
    parse_price,
    parse_sheet,
    parse_sheet_url,
    resolve_column,
    validate_mapping,
)
from app.infrastructure.external.google_sheets import build_csv_url
from app.infrastructure.repositories.item_repository import ItemRepository
from app.services.catalog_drafts import SourceDraft
from app.services.catalog_service import CATALOG_IMPORT_LOCK, CatalogService
from app.services.errors import UnprocessableError
from tests.fakes import FakeUow

BACKEND = Path(__file__).resolve().parents[1]
SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-abcd"

WACOM_TAB = [
    [
        "ГРАФІЧНІ ПЛАНШЕТИ WACOM       ",
        "",
        "НАЯВНІСТЬ",
        "Партнер",
        "RRP(грн)",
        "Гар, місяців",
        "EAN Продукту",
        "КОД УКТЗЕТ",
    ],
    ["Серія Intuos", "", "", "", "", "", "", "02/12/26"],
    ["CTL-4100K-S", "Wacom Intuos S", "у наявності", "2 150", "2 699", "12", "4949268621", "8471"],
    [
        "CTL-4100WLK-S",
        "Wacom Intuos S BT",
        "під замовлення",
        "2 950,50",
        "3 699",
        "12",
        "4949268622",
        "8471",
    ],
    ["Монітор-планшети", "", "", "", "", "", "", ""],
    ["Монітор-планшет серія Wacom One", "", "", "", "", "", "", ""],
    ["DTC133W0B", "Wacom One 13", "у наявності", "11 000", "13 999", "24", "4949268623", "8471"],
    ["", "Рядок без артикула", "", "", "", "", "", ""],
]
XPPEN_TAB = [
    ["", "", "", "", "", "", "", "", "02.12.2026"],
    ["NO.", "Артикул", "Назва", "Наявність", "Партнер", "RRP", "Гарантія", "EAN", "КОД УКТЗЕТ"],
    ["XP-Pen Графічні планшети", "", "", "", "", "", "", "", ""],
    ["1", "DECO01V2", "XP-Pen Deco 01 V2", "у наявності", "1 200", "1 599", "12", "6936", "8471"],
]
WACOM_MAP = {
    "article": "ГРАФІЧНІ ПЛАНШЕТИ WACOM",
    "name": "#B",
    "availability": "НАЯВНІСТЬ",
    "wholesale_price": "Партнер",
    "rrp_price": "RRP(грн)",
    "warranty": "Гар, місяців",
    "ean": "EAN Продукту",
}


_ITEM_FIELDS = (
    "rrp_price",
    "wholesale_price",
    "ean",
    "warranty",
    "category",
    "description",
    "image_url",
    "original_url",
)


def _draft(rows_map=WACOM_MAP, **extra):
    return SourceDraft(sheet_id=SHEET_ID, brand="Wacom", column_map=dict(rows_map), **extra)


def _source(source_id=1, column_map=WACOM_MAP, **extra):
    fields = {
        "id": source_id,
        "name": "WACOM",
        "kind": "google_sheet",
        "sheet_id": SHEET_ID,
        "gid": "0",
        "sheet_name": "WACOM",
        "file_name": None,
        "brand": "Wacom",
        "column_map": dict(column_map),
        "sections_as_category": True,
        "last_import_at": None,
        "last_result": None,
    }
    return SimpleNamespace(**{**fields, **extra})


def _service(uow, rows=WACOM_TAB):
    return CatalogService(uow, fetch_table=AsyncMock(return_value=[list(r) for r in rows]))


def testCsvUrlPrefersGidOverSheetName():
    assert build_csv_url("ID", "Лист1", "42").endswith("export?format=csv&gid=42")
    assert build_csv_url("ID", "Лист1").endswith("&sheet=Лист1")


@pytest.mark.parametrize(
    "value, expected",
    [
        (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=123", (SHEET_ID, "123")),
        (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?gid=7#gid=7", (SHEET_ID, "7")),
        (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/", (SHEET_ID, "")),
        (f"  {SHEET_ID} ", (SHEET_ID, "")),
    ],
)
def testParseSheetUrl(value, expected):
    assert parse_sheet_url(value) == expected


def testHeaderLineFoundBySynonymsOrByMappedHeaders():
    assert detect_header_line(WACOM_TAB) == 0
    assert detect_header_line(XPPEN_TAB) == 1
    assert detect_header_line(XPPEN_TAB, {"article": "Артикул", "name": "Назва"}) == 1
    assert detect_header_line(XPPEN_TAB, {"article": "Артикул", "name": "Найменування"}) is None
    assert detect_header_line([["a", "b"], ["1", "2"]]) is None


def testDetectMappingUsesSynonymsAndColumnLettersForBlankHeaders():
    assert detect_mapping(XPPEN_TAB[1]) == {
        "article": "Артикул",
        "name": "Назва",
        "availability": "Наявність",
        "wholesale_price": "Партнер",
        "rrp_price": "RRP",
        "warranty": "Гарантія",
        "ean": "EAN",
    }
    headers = WACOM_TAB[0]
    assert column_ref(headers, 1) == "#B"
    assert column_ref(["Ціна", "ціна "], 0) == "#A"
    assert resolve_column(headers, "#B") == 1
    assert resolve_column(headers, "графічні  планшети wacom") == 0
    assert resolve_column(["Ціна", "ціна"], "Ціна") is None


def testValidateMappingRequiresArticleAndNameAndDropsUnknownFields():
    assert validate_mapping({"article": " A ", "name": "B", "bogus": "C", "ean": ""}) == {
        "article": "A",
        "name": "B",
    }
    with pytest.raises(MappingError, match="Назва"):
        validate_mapping({"article": "A"})


def testParseSheetReadsRowsSectionsAndPrices():
    sheet = parse_sheet(WACOM_TAB, WACOM_MAP)

    assert sheet.header_line == 1
    assert [r.article for r in sheet.rows] == ["CTL-4100K-S", "CTL-4100WLK-S", "DTC133W0B"]
    first, second, third = sheet.rows
    assert (first.category, first.rrp_price, first.wholesale_price) == (
        "Серія Intuos",
        Decimal("2699"),
        Decimal("2150"),
    )
    assert second.wholesale_price == Decimal("2950.50")
    assert third.category == "Монітор-планшет серія Wacom One"
    assert (first.line, third.line) == (3, 7)
    assert sheet.sections == 3
    assert sheet.skipped == [(8, "немає артикула або назви")]


def testSectionsAreIgnoredWhenDisabledAndCategoryColumnWins():
    sheet = parse_sheet(WACOM_TAB, WACOM_MAP, sections_as_category=False)
    assert {r.category for r in sheet.rows} == {None}

    rows = [["Артикул", "Назва", "Категорія"], ["Розділ"], ["A-1", "Item", "Своя"]]
    assert (
        parse_sheet(rows, {"article": "Артикул", "name": "Назва", "category": "Категорія"})
        .rows[0]
        .category
        == "Своя"
    )


def testRenamedColumnStopsTheImportInsteadOfGuessing():
    renamed = [list(r) for r in WACOM_TAB]
    renamed[0][3] = "Ціна партнера"
    with pytest.raises(MappingError, match="«Партнер»"):
        parse_sheet(renamed, WACOM_MAP)


def testOverlongArticleIsSkippedAndTextIsClipped():
    rows = [["Артикул", "Назва", "Категорія"], ["A" * 101, "Item", ""], ["B-1", "Item", "x" * 150]]
    sheet = parse_sheet(rows, {"article": "Артикул", "name": "Назва", "category": "Категорія"})
    assert sheet.skipped == [(2, "задовге поле: article")]
    assert len(sheet.rows[0].category) == 100


@pytest.mark.parametrize(
    "value, expected",
    [
        ("1 299,50", Decimal("1299.50")),
        ("\xa02 000", Decimal("2000")),
        ("-5", None),
        ("NaN", None),
        ("", None),
        ("n/a", None),
    ],
)
def testParsePrice(value, expected):
    assert parse_price(value) == expected


@pytest.mark.asyncio
async def testImportCreatesNewAndUpdatesOnlyChangedFields():
    uow = FakeUow()
    same = SimpleNamespace(
        article="CTL-4100K-S",
        name="Wacom Intuos S",
        brand="Wacom",
        status="у наявності",
        rrp_price=Decimal("2699.00"),
        wholesale_price=Decimal("2150"),
        ean="4949268621",
        warranty="12",
        category="Серія Intuos",
        description=None,
        image_url=None,
        original_url=None,
        catalog_source_id=None,
        missing_from_source_at="old",
    )
    changed = SimpleNamespace(**{**vars(same), "article": "CTL-4100WLK-S", "name": "Old name"})
    uow.items.by_articles = AsyncMock(return_value={"CTL-4100K-S": same, "CTL-4100WLK-S": changed})
    source = _source()
    uow.catalog_sources.get_by_id = AsyncMock(return_value=source)

    outcome = await _service(uow).import_source(source)

    assert (outcome.created, outcome.updated, outcome.unchanged) == (1, 1, 1)
    assert outcome.items_updated[0]["fields"] == [
        "ean",
        "name",
        "rrp_price",
        "status",
        "wholesale_price",
    ]
    assert changed.name == "Wacom Intuos S BT" and changed.wholesale_price == Decimal("2950.50")
    assert same.catalog_source_id == 1 and same.missing_from_source_at is None
    created = uow.items.add.call_args.args[0]
    assert (created.article, created.brand, created.catalog_source_id) == ("DTC133W0B", "Wacom", 1)
    assert source.last_result["created"] == 1 and source.last_import_at is not None
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testPreviewWritesNothing():
    uow = FakeUow()

    preview = await _service(uow).preview(_draft())

    assert preview.outcome.created == 3 and preview.header_line == 1
    assert [r.article for r in preview.rows] == ["CTL-4100K-S", "CTL-4100WLK-S", "DTC133W0B"]
    uow.items.add.assert_not_called()
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testRepeatedArticleIsCreatedOnceWithWarning():
    rows = [["Артикул", "Назва"], ["A-1", "First"], ["a-1 ", "Second"]]
    uow = FakeUow()
    uow.items.by_articles = AsyncMock(return_value={})

    outcome = await _service(uow, rows).import_source(
        _source(column_map={"article": "Артикул", "name": "Назва"})
    )

    assert (outcome.created, outcome.updated) == (1, 1)
    assert "повторюється в рядках 2 і 3" in outcome.warnings[0]
    assert uow.items.add.call_count == 1


@pytest.mark.asyncio
async def testImportUpdatesItemWhoseArticleDiffersOnlyInCase():
    existing = SimpleNamespace(
        article="ctl-4100k-s",
        name="Old",
        brand=None,
        status=None,
        catalog_source_id=None,
        missing_from_source_at=None,
        **dict.fromkeys(
            (
                "rrp_price",
                "wholesale_price",
                "ean",
                "warranty",
                "category",
                "description",
                "image_url",
                "original_url",
            )
        ),
    )
    uow = FakeUow()
    uow.items.by_articles = AsyncMock(return_value={"CTL-4100K-S": existing})

    await _service(uow).import_source(_source())

    assert existing.name == "Wacom Intuos S"


@pytest.mark.asyncio
async def testItemsGoneFromSheetAreMarkedMissing():
    uow = FakeUow()
    gone = SimpleNamespace(article="OLD-1", missing_from_source_at=None)
    kept = SimpleNamespace(article="CTL-4100K-S", missing_from_source_at=None)
    uow.catalog_sources.items_of = AsyncMock(return_value=[gone, kept])

    outcome = await _service(uow).import_source(_source())

    assert outcome.missing == 1 and gone.missing_from_source_at is not None
    assert kept.missing_from_source_at is None


@pytest.mark.asyncio
async def testMassDisappearanceIsTreatedAsBrokenMapping():
    uow = FakeUow()
    owned = [SimpleNamespace(article=f"OLD-{i}", missing_from_source_at=None) for i in range(10)]
    uow.catalog_sources.items_of = AsyncMock(return_value=owned)

    outcome = await _service(uow).import_source(_source())

    assert outcome.missing == 0
    assert all(item.missing_from_source_at is None for item in owned)
    assert "схоже на помилку зіставлення" in outcome.warnings[0]


@pytest.mark.asyncio
async def testFailedImportIsRecordedOnSourceWithoutPartialWrites():
    uow = FakeUow()
    source = _source(column_map={"article": "Артикул", "name": "Назва"})
    uow.catalog_sources.get_by_id = AsyncMock(return_value=source)

    outcome = await _service(uow).import_source(source)

    assert "У таблиці немає колонок" in outcome.error
    uow.rollback.assert_awaited_once()
    uow.items.add.assert_not_called()
    assert source.last_result["error"] == outcome.error


@pytest.mark.asyncio
async def testImportLocksCatalogBeforeReadingIt():
    calls = []
    uow = FakeUow()
    uow.advisory_lock = AsyncMock(side_effect=lambda key: calls.append(("lock", key)))
    uow.items.by_articles = AsyncMock(side_effect=lambda arts: calls.append(("read",)) or {})

    await _service(uow).import_source(_source())

    assert calls == [("lock", CATALOG_IMPORT_LOCK), ("read",)]


@pytest.mark.asyncio
async def testBootstrapFromEnvKeepsLegacyGuessesAndBrand():
    uow = FakeUow()
    uow.items.by_articles = AsyncMock(
        return_value={"A": SimpleNamespace(brand="Wacom"), "B": SimpleNamespace(brand="Wacom")}
    )
    with (
        patch.object(settings, "GOOGLE_SHEET_ID", SHEET_ID),
        patch.object(settings, "GOOGLE_SHEET_NAME", "WACOM,XP-PEN"),
        patch.object(settings, "GOOGLE_SHEET_GIDS", "0,5"),
    ):
        fetch = AsyncMock(side_effect=[WACOM_TAB, XPPEN_TAB])
        created = await CatalogService(uow, fetch_table=fetch).bootstrap_from_env()

    wacom, xppen = created
    assert (wacom.name, wacom.gid, wacom.brand) == ("WACOM", "0", "Wacom")
    assert wacom.column_map["article"] == "ГРАФІЧНІ ПЛАНШЕТИ WACOM"
    assert wacom.column_map["name"] == "#B"
    assert wacom.column_map["wholesale_price"] == "Партнер"
    assert xppen.column_map["article"] == "Артикул" and xppen.gid == "5"
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testBootstrapRunsOnlyOnce():
    uow = FakeUow()
    uow.catalog_sources.ever_created = AsyncMock(return_value=True)
    fetch = AsyncMock()
    with patch.object(settings, "GOOGLE_SHEET_ID", SHEET_ID):
        assert await CatalogService(uow, fetch_table=fetch).bootstrap_from_env() == []
    fetch.assert_not_awaited()


@pytest.mark.asyncio
async def testImportAllBootstrapsThenImportsActiveSources():
    uow = FakeUow()
    source = _source()
    uow.catalog_sources.list_ordered = AsyncMock(side_effect=[[], [source]])
    service = _service(uow)
    service.bootstrap_from_env = AsyncMock(return_value=[])

    outcomes = await service.import_all()

    service.bootstrap_from_env.assert_awaited_once()
    uow.catalog_sources.list_ordered.assert_awaited_with(active_only=True)
    assert [o.source_name for o in outcomes] == ["WACOM"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "sheet_id, gid", [("short", ""), ("https://evil.example/x", ""), (SHEET_ID, "12a")]
)
async def testDraftRejectsBadSheetReferences(sheet_id, gid):
    with pytest.raises(UnprocessableError):
        await _service(FakeUow()).preview(
            SourceDraft(sheet_id=sheet_id, gid=gid, column_map=WACOM_MAP)
        )


@pytest.mark.asyncio
async def testCreateSourceFromUrlStoresIdAndGid():
    uow = FakeUow()
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=77"

    source = await _service(uow).create("WACOM", SourceDraft(sheet_id=url, column_map=WACOM_MAP))

    assert (source.sheet_id, source.gid, source.name) == (SHEET_ID, "77", "WACOM")
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def testInspectSuggestsHeaderAndMapping():
    inspection = await _service(FakeUow(), XPPEN_TAB).inspect(
        f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=5"
    )
    assert (inspection.gid, inspection.header_line) == ("5", 2)
    assert inspection.column_map["rrp_price"] == "RRP"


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


def testTestsIgnoreCredentialsFromDotEnvInWorkingDirectory(tmp_path):
    (tmp_path / ".env").write_text("TELEGRAM_BOT_TOKEN=real-token\nDEBUG=True\n")
    probe = (
        f"import sys; sys.path.insert(0, {str(BACKEND)!r}); sys.path.insert(0, {str(BACKEND)!r});"
        "import tests.conftest; from app.core.config import settings as s;"
        "print(repr(s.TELEGRAM_BOT_TOKEN), s.DEBUG)"
    )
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
