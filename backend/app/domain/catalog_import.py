import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, urlsplit

HEADER_SCAN_ROWS = 10
PREVIEW_ROWS = 20

_DATE_LIKE = re.compile(r"^[\d./\s]+$")
_SPACES = re.compile(r"\s+")
_SHEET_ID = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")
_COLUMN_REF = re.compile(r"^#([A-Z]{1,3})$")


@dataclass(frozen=True)
class CatalogField:
    key: str
    label: str
    synonyms: tuple[str, ...]
    required: bool = False


CATALOG_FIELDS: tuple[CatalogField, ...] = (
    CatalogField("article", "Артикул", ("артикул", "article", "sku", "код товару"), True),
    CatalogField("name", "Назва", ("назва", "найменування", "name", "товар"), True),
    CatalogField("availability", "Наявність", ("наявність", "availability", "stock")),
    CatalogField(
        "rrp_price", "РРЦ", ("rrp", "rrp(грн)", "ррц", "роздріб", "роздрібна ціна", "price")
    ),
    CatalogField(
        "wholesale_price",
        "Партнерська ціна",
        ("партнер", "партнерська ціна", "опт", "оптова", "оптова ціна", "wholesale"),
    ),
    CatalogField("warranty", "Гарантія", ("гарантія", "гар, місяців", "warranty")),
    CatalogField("ean", "EAN", ("ean", "ean продукту", "штрихкод", "barcode")),
    CatalogField("category", "Категорія", ("категорія", "category")),
    CatalogField("brand", "Бренд", ("бренд", "brand")),
    CatalogField("description", "Опис", ("опис", "description")),
    CatalogField("image_url", "Фото", ("фото", "image", "image_url")),
    CatalogField("original_url", "Посилання", ("посилання", "url")),
)
FIELD_KEYS = tuple(f.key for f in CATALOG_FIELDS)
REQUIRED_FIELDS = tuple(f.key for f in CATALOG_FIELDS if f.required)
_PRICE_FIELDS = ("rrp_price", "wholesale_price")
MAX_LENGTHS = {
    "article": 100,
    "name": 255,
    "category": 100,
    "availability": 100,
    "warranty": 50,
    "ean": 50,
    "brand": 100,
    "image_url": 500,
    "original_url": 500,
}


SOURCE_GOOGLE_SHEET = "google_sheet"
SOURCE_FILE = "file"
SOURCE_KINDS = (SOURCE_GOOGLE_SHEET, SOURCE_FILE)


class MappingError(ValueError):
    pass


@dataclass(frozen=True)
class CatalogRow:
    line: int
    article: str
    name: str
    category: str | None = None
    availability: str | None = None
    rrp_price: Decimal | None = None
    wholesale_price: Decimal | None = None
    warranty: str | None = None
    ean: str | None = None
    brand: str | None = None
    description: str | None = None
    image_url: str | None = None
    original_url: str | None = None


@dataclass
class ParsedSheet:
    header_line: int
    headers: list[str]
    rows: list[CatalogRow] = field(default_factory=list)
    skipped: list[tuple[int, str]] = field(default_factory=list)
    sections: int = 0


def normalize_header(text: str) -> str:
    return _SPACES.sub(" ", (text or "").strip()).lower()


def column_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _letter_index(letters: str) -> int:
    index = 0
    for char in letters:
        index = index * 26 + ord(char) - 64
    return index - 1


def column_ref(headers: list[str], index: int) -> str:
    name = normalize_header(headers[index]) if index < len(headers) else ""
    if name and sum(normalize_header(h) == name for h in headers) == 1:
        return headers[index].strip()
    return f"#{column_letter(index)}"


def resolve_column(headers: list[str], ref: str) -> int | None:
    match = _COLUMN_REF.match(ref or "")
    if match:
        return _letter_index(match.group(1))
    wanted = normalize_header(ref)
    if not wanted:
        return None
    found = [i for i, h in enumerate(headers) if normalize_header(h) == wanted]
    return found[0] if len(found) == 1 else None


def _synonym_field(header: str) -> str | None:
    name = normalize_header(header)
    for catalog_field in CATALOG_FIELDS:
        if name in catalog_field.synonyms:
            return catalog_field.key
    return None


def detect_header_line(rows: list[list[str]], column_map: dict | None = None) -> int | None:
    named = [ref for ref in (column_map or {}).values() if ref and not _COLUMN_REF.match(ref)]
    best, best_score = None, 1
    for index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        if named:
            if all(resolve_column(row, ref) is not None for ref in named):
                return index
            continue
        score = sum(1 for cell in row if _synonym_field(cell))
        if score > best_score:
            best, best_score = index, score
    return best


def detect_mapping(headers: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for index, header in enumerate(headers):
        key = _synonym_field(header)
        if key and key not in mapping:
            mapping[key] = column_ref(headers, index)
    return mapping


def validate_mapping(column_map: dict) -> dict[str, str]:
    cleaned = {k: v.strip() for k, v in (column_map or {}).items() if k in FIELD_KEYS and v}
    missing = [f.label for f in CATALOG_FIELDS if f.required and f.key not in cleaned]
    if missing:
        raise MappingError("Не вказано колонку: " + ", ".join(missing))
    return cleaned


def parse_price(value: str | None) -> Decimal | None:
    if not value:
        return None
    cleaned = value.replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
    try:
        price = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None
    return price if price.is_finite() and price >= 0 else None


def _clip(key: str, value: str | None) -> str | None:
    if not value:
        return None
    limit = MAX_LENGTHS.get(key)
    return value[:limit] if limit else value


def _meaningful(row: list[str]) -> list[str]:
    return [c.strip() for c in row if c.strip() and not _DATE_LIKE.match(c.strip())]


def section_title(row: list[str], name_column: int) -> str | None:
    cells = [
        (i, c.strip()) for i, c in enumerate(row) if c.strip() and not _DATE_LIKE.match(c.strip())
    ]
    if len(cells) != 1 or cells[0][0] == name_column:
        return None
    return cells[0][1]


def _header_problem(rows: list[list[str]], mapping: dict) -> str:
    scanned = rows[:HEADER_SCAN_ROWS]
    absent = [
        ref
        for ref in mapping.values()
        if not _COLUMN_REF.match(ref) and all(resolve_column(row, ref) is None for row in scanned)
    ]
    if absent:
        names = ", ".join(f"«{ref}»" for ref in absent)
        return f"У таблиці немає колонок: {names}. Перевірте таблицю або зіставлення джерела"
    return "Колонки із зіставлення знайдено в різних рядках: заголовки мають бути в одному рядку"


def parse_sheet(
    rows: list[list[str]], column_map: dict, sections_as_category: bool = True
) -> ParsedSheet:
    mapping = validate_mapping(column_map)
    header_index = detect_header_line(rows, mapping)
    if header_index is None:
        raise MappingError(_header_problem(rows, mapping))
    headers = rows[header_index]
    columns: dict[str, int] = {}
    for key, ref in mapping.items():
        index = resolve_column(headers, ref)
        if index is None:
            raise MappingError(f"Колонку «{ref}» не знайдено в таблиці")
        columns[key] = index

    sheet = ParsedSheet(header_line=header_index + 1, headers=headers)
    category = None
    for index, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        values = {key: (row[col].strip() if col < len(row) else "") for key, col in columns.items()}
        if not values["article"] or not values["name"]:
            title = section_title(row, columns["name"])
            if title:
                sheet.sections += 1
                category = title if sections_as_category else None
            elif _meaningful(row):
                sheet.skipped.append((index, "немає артикула або назви"))
            continue
        too_long = [key for key in ("article", "name") if len(values[key]) > MAX_LENGTHS[key]]
        if too_long:
            sheet.skipped.append((index, f"задовге поле: {', '.join(too_long)}"))
            continue
        prices = {key: parse_price(values.get(key)) for key in _PRICE_FIELDS}
        values["category"] = values.get("category") or category or ""
        text = {
            key: _clip(key, values.get(key))
            for key in FIELD_KEYS
            if key not in _PRICE_FIELDS and key not in ("article", "name")
        }
        sheet.rows.append(
            CatalogRow(line=index, article=values["article"], name=values["name"], **prices, **text)
        )
    return sheet


def parse_sheet_url(value: str) -> tuple[str, str]:
    text = (value or "").strip()
    match = _SHEET_ID.search(text)
    if not match:
        return text, ""
    parts = urlsplit(text)
    gid = parse_qs(parts.query).get("gid", [""])[0] or parse_qs(parts.fragment).get("gid", [""])[0]
    return match.group(1), gid
