import re
from dataclasses import asdict, dataclass, field

from app.domain.catalog_import import (
    SOURCE_GOOGLE_SHEET,
    SOURCE_KINDS,
    CatalogRow,
    MappingError,
    detect_header_line,
    detect_mapping,
    parse_sheet_url,
    validate_mapping,
)
from app.domain.models.catalog import CatalogSource
from app.services.errors import UnprocessableError

INSPECT_ROWS = 15
_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,200}$")
_GID_RE = re.compile(r"^\d{0,20}$")


@dataclass
class SourceDraft:
    sheet_id: str
    gid: str = ""
    sheet_name: str = ""
    brand: str | None = None
    column_map: dict = field(default_factory=dict)
    sections_as_category: bool = True
    kind: str = SOURCE_GOOGLE_SHEET

    @classmethod
    def of(cls, source: CatalogSource) -> "SourceDraft":
        return cls(
            sheet_id=source.sheet_id,
            gid=source.gid,
            sheet_name=source.sheet_name,
            brand=source.brand,
            column_map=source.column_map,
            sections_as_category=source.sections_as_category,
            kind=source.kind,
        )


@dataclass(frozen=True)
class Inspection:
    sheet_id: str
    gid: str
    rows: list[list[str]]
    header_line: int | None
    column_map: dict
    sheet_name: str = ""
    sheets: list[str] = field(default_factory=list)


@dataclass
class ImportOutcome:
    source_id: int | None
    source_name: str
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0
    missing: int = 0
    sections: int = 0
    error: str | None = None
    warnings: list[str] = field(default_factory=list)
    items_created: list[dict] = field(default_factory=list)
    items_updated: list[dict] = field(default_factory=list)
    items_skipped: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Preview:
    outcome: ImportOutcome
    header_line: int
    headers: list[str]
    rows: list[CatalogRow]


def sheet_ref(url: str, gid: str = "") -> tuple[str, str]:
    sheet_id, url_gid = parse_sheet_url(url)
    gid = (gid or url_gid or "").strip()
    if not _SHEET_ID_RE.match(sheet_id):
        raise UnprocessableError("Некоректне посилання або ID Google-таблиці")
    if not _GID_RE.match(gid):
        raise UnprocessableError("Некоректний gid вкладки")
    return sheet_id, gid


def clean_draft(draft: SourceDraft) -> SourceDraft:
    if draft.kind not in SOURCE_KINDS:
        raise UnprocessableError("Невідомий тип джерела")
    sheet_id, gid = "", ""
    if draft.kind == SOURCE_GOOGLE_SHEET:
        sheet_id, gid = sheet_ref(draft.sheet_id, draft.gid)
    try:
        column_map = validate_mapping(draft.column_map)
    except MappingError as exc:
        raise UnprocessableError(str(exc)) from exc
    return SourceDraft(
        sheet_id=sheet_id,
        gid=gid,
        sheet_name=(draft.sheet_name or "").strip(),
        brand=(draft.brand or "").strip() or None,
        column_map=column_map,
        sections_as_category=draft.sections_as_category,
        kind=draft.kind,
    )


def source_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise UnprocessableError("Вкажіть назву джерела")
    return cleaned[:100]


def inspection(
    rows: list[list[str]],
    sheet_id: str = "",
    gid: str = "",
    sheet_name: str = "",
    sheets: list[str] | None = None,
) -> Inspection:
    header_index = detect_header_line(rows)
    column_map = detect_mapping(rows[header_index]) if header_index is not None else {}
    return Inspection(
        sheet_id=sheet_id,
        gid=gid,
        rows=rows[:INSPECT_ROWS],
        header_line=None if header_index is None else header_index + 1,
        column_map=column_map,
        sheet_name=sheet_name,
        sheets=sheets or [],
    )
