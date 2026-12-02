import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import PurePath

import openpyxl

from app.core.config import settings

XLSX_EXTENSIONS = (".xlsx", ".xlsm")
CSV_EXTENSIONS = (".csv", ".txt")
_CSV_ENCODINGS = ("utf-8-sig", "cp1251")
_CSV_DELIMITERS = ";,\t"


class TableFileError(ValueError):
    pass


@dataclass(frozen=True)
class TableFile:
    rows: list[list[str]]
    sheet: str = ""
    sheets: list[str] = field(default_factory=list)


def read_table_file(
    content: bytes, filename: str, sheet: str = "", any_single_sheet: bool = False
) -> TableFile:
    extension = PurePath(filename or "").suffix.lower()
    if extension in XLSX_EXTENSIONS:
        return _read_xlsx(content, sheet, any_single_sheet)
    if extension in CSV_EXTENSIONS:
        return TableFile(rows=_limit(_read_csv(content)))
    if extension == ".xls":
        raise TableFileError("Формат .xls не підтримується. Збережіть файл як .xlsx або .csv")
    raise TableFileError("Підтримуються файли .xlsx і .csv")


def cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "так" if value else "ні"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return (
            value.strftime("%d.%m.%Y")
            if value.time() == time()
            else value.strftime("%d.%m.%Y %H:%M")
        )
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    return str(value).strip()


def _limit(rows: list[list[str]]) -> list[list[str]]:
    if len(rows) > settings.CATALOG_UPLOAD_MAX_ROWS:
        raise TableFileError(
            f"У файлі більше {settings.CATALOG_UPLOAD_MAX_ROWS} рядків. Розділіть прайс на частини"
        )
    return rows


def _check_archive(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            unpacked = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise TableFileError("Файл пошкоджений або це не .xlsx") from exc
    if unpacked > settings.CATALOG_UPLOAD_MAX_UNPACKED_MB * 1024 * 1024:
        raise TableFileError("Файл занадто великий після розпакування")


def _read_xlsx(content: bytes, sheet: str, any_single_sheet: bool) -> TableFile:
    _check_archive(content)
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise TableFileError("Не вдалося прочитати .xlsx файл") from exc
    try:
        sheets = list(workbook.sheetnames)
        if sheet and sheet not in sheets:
            if not (any_single_sheet and len(sheets) == 1):
                raise TableFileError(f"У файлі немає аркуша «{sheet}». Аркуші: {', '.join(sheets)}")
            sheet = ""
        worksheet = workbook[sheet] if sheet else workbook.worksheets[0]
        worksheet.reset_dimensions()
        rows = []
        for values in worksheet.iter_rows(values_only=True):
            rows.append([cell_text(v) for v in values])
            _limit(rows)
        return TableFile(rows=rows, sheet=worksheet.title, sheets=sheets)
    finally:
        workbook.close()


def _decode(content: bytes) -> str:
    for encoding in _CSV_ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise TableFileError("Не вдалося визначити кодування CSV. Збережіть файл у UTF-8")


def _read_csv(content: bytes) -> list[list[str]]:
    text = _decode(content)
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=_CSV_DELIMITERS)
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    try:
        return [
            [cell.strip() for cell in row]
            for row in csv.reader(io.StringIO(text), delimiter=delimiter)
        ]
    except csv.Error as exc:
        raise TableFileError(f"Не вдалося розібрати CSV: {exc}") from exc
