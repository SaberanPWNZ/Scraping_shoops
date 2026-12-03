import io
from datetime import datetime
from unittest.mock import AsyncMock, patch

import openpyxl
import pytest

from app.core.config import settings
from app.infrastructure.external.table_files import TableFileError, cell_text, read_table_file
from app.services.catalog_drafts import SourceDraft, clean_draft
from app.services.catalog_service import CatalogService
from app.services.errors import UnprocessableError
from tests.fakes import FakeUow
from tests.test_catalog_import import WACOM_MAP, WACOM_TAB, _source


def _xlsx(sheets: dict[str, list[list]]) -> bytes:
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        worksheet = workbook.create_sheet(title)
        for row in rows:
            worksheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


PRICE = _xlsx(
    {
        "Wacom": WACOM_TAB,
        "Дати": [["Артикул", "Ціна", "Оновлено"], ["A1", 12999.0, datetime(2026, 12, 1)]],
    }
)


@pytest.mark.parametrize(
    "value, text",
    [
        (None, ""),
        (12999.0, "12999"),
        (3999.5, "3999.5"),
        (42, "42"),
        (datetime(2026, 12, 1), "01.12.2026"),
        (datetime(2026, 12, 1, 9, 30), "01.12.2026 09:30"),
        ("  Wacom ", "Wacom"),
        (True, "так"),
    ],
)
def testCellText(value, text):
    assert cell_text(value) == text


def testXlsxReadsFirstSheetAndListsAllSheets():
    table = read_table_file(PRICE, "прайс.XLSX")
    assert table.sheets == ["Wacom", "Дати"]
    assert table.sheet == "Wacom"
    assert table.rows[2][:5] == ["CTL-4100K-S", "Wacom Intuos S", "у наявності", "2 150", "2 699"]


def testXlsxReadsChosenSheetWithNumbersAndDates():
    table = read_table_file(PRICE, "price.xlsx", "Дати")
    assert table.rows == [["Артикул", "Ціна", "Оновлено"], ["A1", "12999", "01.12.2026"]]


@pytest.mark.parametrize(
    "content, name, sheet, message",
    [
        (PRICE, "price.xlsx", "Ніде", "немає аркуша «Ніде»"),
        (b"not a zip", "price.xlsx", "", "пошкоджений"),
        (b"x", "price.xls", "", "Збережіть файл як .xlsx"),
        (b"x", "price.pdf", "", "Підтримуються файли"),
    ],
)
def testUnreadableFilesExplainWhy(content, name, sheet, message):
    with pytest.raises(TableFileError, match=message):
        read_table_file(content, name, sheet)


def testXlsxLimitsRowsAndUnpackedSize():
    with (
        patch.object(settings, "CATALOG_UPLOAD_MAX_ROWS", 3),
        pytest.raises(TableFileError, match="більше 3 рядків"),
    ):
        read_table_file(PRICE, "price.xlsx")
    with (
        patch.object(settings, "CATALOG_UPLOAD_MAX_UNPACKED_MB", 0),
        pytest.raises(TableFileError, match="після розпакування"),
    ):
        read_table_file(PRICE, "price.xlsx")


@pytest.mark.parametrize(
    "content",
    [
        "Артикул;Назва;РРЦ\nA1;Wacom One;13 999\n".encode("utf-8-sig"),
        "Артикул,Назва,РРЦ\nA1,Wacom One,13 999\n".encode("cp1251"),
        "Артикул\tНазва\tРРЦ\nA1\tWacom One\t13 999\n".encode(),
    ],
    ids=["utf8-bom-semicolon", "cp1251-comma", "tab"],
)
def testCsvDetectsEncodingAndDelimiter(content):
    table = read_table_file(content, "price.csv")
    assert table.rows == [["Артикул", "Назва", "РРЦ"], ["A1", "Wacom One", "13 999"]]
    assert table.sheets == []


def testCsvKeepsQuotedDelimiters():
    content = 'Артикул,Назва\nA1,"Wacom One 13, 2024"\n'.encode()
    assert read_table_file(content, "a.csv").rows[1] == ["A1", "Wacom One 13, 2024"]


def _fileSource(**extra):
    return _source(kind="file", sheet_id="", gid="", sheet_name="Wacom", **extra)


def testFileDraftDoesNotNeedASheetLink():
    draft = clean_draft(SourceDraft(sheet_id="junk", gid="x", column_map=WACOM_MAP, kind="file"))
    assert (draft.kind, draft.sheet_id, draft.gid) == ("file", "", "")
    with pytest.raises(UnprocessableError, match="Невідомий тип"):
        clean_draft(SourceDraft(sheet_id="", column_map=WACOM_MAP, kind="ftp"))


@pytest.mark.asyncio
async def testInspectFileDetectsHeaderAndMapping():
    inspection = await CatalogService(FakeUow()).inspect_file(PRICE, "price.xlsx")
    assert (inspection.sheet_name, inspection.sheets) == ("Wacom", ["Wacom", "Дати"])
    assert inspection.header_line == 1
    assert inspection.column_map["rrp_price"] == "RRP(грн)"


@pytest.mark.asyncio
async def testPreviewUsesUploadedRowsWithoutFetching():
    fetch = AsyncMock()
    service = CatalogService(FakeUow(), fetch_table=fetch)
    rows = await service.read_table(PRICE, "price.xlsx", "Wacom")
    draft = SourceDraft(sheet_id="", column_map=WACOM_MAP, kind="file", sheet_name="Wacom")

    preview = await service.preview(draft, table=rows)

    assert preview.outcome.created == 3
    fetch.assert_not_awaited()


@pytest.mark.asyncio
async def testImportFileCreatesItemsAndRemembersFileName():
    uow = FakeUow()
    source = _fileSource()
    uow.catalog_sources.get_by_id = AsyncMock(return_value=source)

    outcome = await CatalogService(uow).import_file(1, PRICE, "C:\\fakepath\\прайс грудень.xlsx")

    assert outcome.error is None and outcome.created == 3
    assert uow.items.add.call_count == 3
    assert source.file_name == "прайс грудень.xlsx"
    assert source.last_result["created"] == 3


@pytest.mark.asyncio
async def testBrokenFileIsRejectedBeforeTouchingTheSource():
    uow = FakeUow()
    source = _fileSource()
    uow.catalog_sources.get_by_id = AsyncMock(return_value=source)

    with pytest.raises(UnprocessableError, match="пошкоджений"):
        await CatalogService(uow).import_file(1, b"oops", "price.xlsx")

    assert source.last_result is None
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def testFileAndSheetSourcesCannotBeSwapped():
    uow = FakeUow()
    sheet_source = _source()
    uow.catalog_sources.get_by_id = AsyncMock(return_value=sheet_source)
    service = CatalogService(uow)

    with pytest.raises(UnprocessableError, match="Google-таблиці"):
        await service.import_file(1, PRICE, "price.xlsx")
    with pytest.raises(UnprocessableError, match="Завантажте файл"):
        await service.import_source(_fileSource())
    assert sheet_source.last_result is None


@pytest.mark.asyncio
async def testScheduledImportSkipsFileSources():
    uow = FakeUow()
    sheet, upload = _source(source_id=1), _fileSource(source_id=2)
    uow.catalog_sources.list_ordered = AsyncMock(return_value=[sheet, upload])
    uow.catalog_sources.get_by_id = AsyncMock(return_value=sheet)
    fetch = AsyncMock(return_value=[list(r) for r in WACOM_TAB])

    outcomes = await CatalogService(uow, fetch_table=fetch).import_all()

    assert [o.source_id for o in outcomes] == [1]
    assert fetch.await_count == 1
    assert upload.last_result is None


def testRenamedSingleSheetIsAcceptedOnlyWhenAllowed():
    renamed = _xlsx({"Грудень": [["Артикул", "Назва"], ["A1", "Wacom"]]})
    with pytest.raises(TableFileError, match="Аркуші: Грудень"):
        read_table_file(renamed, "price.xlsx", "Wacom")
    table = read_table_file(renamed, "price.xlsx", "Wacom", any_single_sheet=True)
    assert (table.sheet, table.rows[1]) == ("Грудень", ["A1", "Wacom"])
    with pytest.raises(TableFileError, match="немає аркуша"):
        read_table_file(PRICE, "price.xlsx", "Ніде", any_single_sheet=True)
