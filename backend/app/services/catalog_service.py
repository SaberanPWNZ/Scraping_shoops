import asyncio
import logging
import re
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import PureWindowsPath

from app.core.config import settings
from app.domain.catalog_import import (
    PREVIEW_ROWS,
    SOURCE_FILE,
    SOURCE_GOOGLE_SHEET,
    SOURCE_KINDS,
    CatalogRow,
    MappingError,
    ParsedSheet,
    column_ref,
    detect_header_line,
    detect_mapping,
    parse_sheet,
    parse_sheet_url,
    validate_mapping,
)
from app.domain.models.catalog import CatalogSource
from app.domain.models.item import Item, article_key
from app.infrastructure.external.google_sheets import fetch_sheet_table
from app.infrastructure.external.table_files import TableFileError, read_table_file
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError, UnprocessableError

logger = logging.getLogger(__name__)

# Without it a concurrent import (beat + manual) hits the unique article index and fails whole.
CATALOG_IMPORT_LOCK = 7_340_001

INSPECT_ROWS = 15
_UPDATABLE = (
    "rrp_price",
    "wholesale_price",
    "ean",
    "warranty",
    "category",
    "description",
    "image_url",
    "original_url",
)
_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,200}$")
_GID_RE = re.compile(r"^\d{0,20}$")

FetchTable = Callable[[str, str, str], Awaitable[list[list[str]]]]


@dataclass
class SourceDraft:
    sheet_id: str
    gid: str = ""
    sheet_name: str = ""
    brand: str | None = None
    column_map: dict = field(default_factory=dict)
    sections_as_category: bool = True
    kind: str = SOURCE_GOOGLE_SHEET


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


def _changes(item: Item, row: CatalogRow, brand: str | None) -> dict:
    wanted = {"name": row.name}
    if brand:
        wanted["brand"] = brand
    if row.availability:
        wanted["status"] = row.availability
    for name in _UPDATABLE:
        value = getattr(row, name)
        if value is not None:
            wanted[name] = value
    return {k: v for k, v in wanted.items() if getattr(item, k) != v}


def _new_item(row: CatalogRow, brand: str | None, source_id: int | None) -> Item:
    return Item(
        name=row.name,
        article=row.article,
        brand=brand,
        status=row.availability,
        catalog_source_id=source_id,
        **{name: getattr(row, name) for name in _UPDATABLE},
    )


def _summary(row: CatalogRow) -> dict:
    return {"article": row.article, "name": row.name}


def clean_draft(draft: SourceDraft) -> SourceDraft:
    if draft.kind not in SOURCE_KINDS:
        raise UnprocessableError("Невідомий тип джерела")
    sheet_id, gid = "", ""
    if draft.kind == SOURCE_GOOGLE_SHEET:
        sheet_id, gid = parse_sheet_url(draft.sheet_id)
        gid = (draft.gid or gid or "").strip()
        if not _SHEET_ID_RE.match(sheet_id):
            raise UnprocessableError("Некоректне посилання або ID Google-таблиці")
        if not _GID_RE.match(gid):
            raise UnprocessableError("Некоректний gid вкладки")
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


class CatalogService:
    def __init__(self, uow: UnitOfWork, fetch_table: FetchTable | None = None):
        self._uow = uow
        self._fetch_table = fetch_table or fetch_sheet_table

    async def list_sources(self) -> list[CatalogSource]:
        return await self._uow.catalog_sources.list_ordered()

    async def get(self, source_id: int) -> CatalogSource:
        source = await self._uow.catalog_sources.get_by_id(source_id)
        if not source:
            raise NotFoundError("Catalog source not found")
        return source

    async def inspect(self, url: str, gid: str = "", sheet_name: str = "") -> Inspection:
        sheet_id, url_gid = parse_sheet_url(url)
        gid = gid or url_gid
        if not _SHEET_ID_RE.match(sheet_id) or not _GID_RE.match(gid):
            raise UnprocessableError("Некоректне посилання або ID Google-таблиці")
        rows = await self._fetch(sheet_id, gid, sheet_name)
        return _inspection(rows, sheet_id=sheet_id, gid=gid)

    async def read_table(self, content: bytes, filename: str, sheet: str = "") -> list[list[str]]:
        return (await self._read_file(content, filename, sheet)).rows

    async def inspect_file(self, content: bytes, filename: str, sheet: str = "") -> Inspection:
        table = await self._read_file(content, filename, sheet)
        return _inspection(table.rows, sheet_name=table.sheet, sheets=table.sheets)

    async def preview(
        self,
        draft: SourceDraft,
        source_id: int | None = None,
        table: list[list[str]] | None = None,
    ) -> Preview:
        draft = clean_draft(draft)
        sheet = await self._parse(draft, table)
        outcome = ImportOutcome(source_id=source_id, source_name="")
        await self._plan(outcome, sheet, draft.brand, source_id, apply=False)
        return Preview(outcome, sheet.header_line, sheet.headers, sheet.rows[:PREVIEW_ROWS])

    async def create(self, name: str, draft: SourceDraft, is_active: bool = True) -> CatalogSource:
        draft = clean_draft(draft)
        source = self._uow.catalog_sources.add(
            CatalogSource(name=self._name(name), is_active=is_active, **asdict(draft))
        )
        await self._uow.commit()
        await self._uow.refresh(source)
        return source

    async def update(
        self, source_id: int, name: str, draft: SourceDraft, is_active: bool
    ) -> CatalogSource:
        source = await self.get(source_id)
        draft = clean_draft(draft)
        source.name = self._name(name)
        source.is_active = is_active
        for key, value in asdict(draft).items():
            setattr(source, key, value)
        await self._uow.commit()
        await self._uow.refresh(source)
        return source

    async def delete(self, source_id: int) -> None:
        await self._uow.catalog_sources.remove(await self.get(source_id))
        await self._uow.commit()

    async def import_file(self, source_id: int, content: bytes, filename: str) -> ImportOutcome:
        source = await self.get(source_id)
        if source.kind != SOURCE_FILE:
            raise UnprocessableError("Це джерело імпортується з Google-таблиці")
        table = await self._read_file(content, filename, source.sheet_name, any_single_sheet=True)
        outcome = await self.import_source(source, table.rows)
        source = await self.get(source_id)
        source.file_name = PureWindowsPath(filename).name[:255] or None
        await self._uow.commit()
        return outcome

    async def import_source(
        self, source: CatalogSource, table: list[list[str]] | None = None
    ) -> ImportOutcome:
        if source.kind == SOURCE_FILE and table is None:
            raise UnprocessableError("Завантажте файл прайсу для цього джерела")
        source_id, name = source.id, source.name
        outcome = ImportOutcome(source_id=source_id, source_name=name)
        draft = SourceDraft(
            sheet_id=source.sheet_id,
            gid=source.gid,
            sheet_name=source.sheet_name,
            brand=source.brand,
            column_map=source.column_map,
            sections_as_category=source.sections_as_category,
            kind=source.kind,
        )
        try:
            sheet = await self._parse(draft, table)
            await self._uow.advisory_lock(CATALOG_IMPORT_LOCK)
            await self._plan(outcome, sheet, source.brand, source_id, apply=True)
            await self._mark_missing(outcome, sheet, source_id)
            self._record(source, outcome)
            await self._uow.commit()
        except Exception as exc:
            await self._uow.rollback()
            outcome = ImportOutcome(source_id=source_id, source_name=name, error=str(exc)[:500])
            source = await self.get(source_id)
            self._record(source, outcome)
            await self._uow.commit()
            logger.error("catalog import failed: source=%s error=%s", name, exc)
        return outcome

    async def import_all(self) -> list[ImportOutcome]:
        if not await self._uow.catalog_sources.list_ordered():
            await self.bootstrap_from_env()
        outcomes = []
        for source in await self._uow.catalog_sources.list_ordered(active_only=True):
            if source.kind != SOURCE_GOOGLE_SHEET:
                continue
            outcome = await self.import_source(source)
            logger.info(
                "catalog import [%s]: created=%s updated=%s unchanged=%s skipped=%s missing=%s",
                outcome.source_name,
                outcome.created,
                outcome.updated,
                outcome.unchanged,
                outcome.skipped,
                outcome.missing,
            )
            outcomes.append(outcome)
        return outcomes

    async def bootstrap_from_env(self) -> list[CatalogSource]:
        if not settings.GOOGLE_SHEET_ID or await self._uow.catalog_sources.ever_created():
            return []
        created = []
        for sheet_name, gid in _legacy_sheets():
            try:
                rows = await self._fetch(settings.GOOGLE_SHEET_ID, gid, sheet_name)
            except Exception as exc:
                logger.error("catalog bootstrap: sheet=%s fetch failed: %s", sheet_name, exc)
                continue
            column_map = _legacy_mapping(rows)
            brand = await self._dominant_brand(rows, column_map) or sheet_name or None
            created.append(
                self._uow.catalog_sources.add(
                    CatalogSource(
                        name=sheet_name or "Google Sheet",
                        sheet_id=settings.GOOGLE_SHEET_ID,
                        gid=gid,
                        sheet_name=sheet_name,
                        brand=brand,
                        column_map=column_map,
                        sections_as_category=True,
                    )
                )
            )
        await self._uow.commit()
        logger.info("catalog bootstrap: created %s sources from env", len(created))
        return created

    async def _fetch(self, sheet_id: str, gid: str, sheet_name: str) -> list[list[str]]:
        try:
            return await self._fetch_table(sheet_id, gid, sheet_name)
        except Exception as exc:
            raise UnprocessableError(f"Не вдалося завантажити таблицю: {exc}") from exc

    async def _read_file(
        self, content: bytes, filename: str, sheet: str, any_single_sheet: bool = False
    ):
        try:
            return await asyncio.to_thread(
                read_table_file, content, filename, sheet, any_single_sheet
            )
        except TableFileError as exc:
            raise UnprocessableError(str(exc)) from exc

    async def _parse(self, draft: SourceDraft, table: list[list[str]] | None = None) -> ParsedSheet:
        if table is not None:
            rows = table
        else:
            rows = await self._fetch(draft.sheet_id, draft.gid, draft.sheet_name)
        try:
            return parse_sheet(rows, draft.column_map, draft.sections_as_category)
        except MappingError as exc:
            raise UnprocessableError(str(exc)) from exc

    async def _plan(
        self,
        outcome: ImportOutcome,
        sheet: ParsedSheet,
        source_brand: str | None,
        source_id: int | None,
        apply: bool,
    ) -> None:
        outcome.total_rows = len(sheet.rows) + len(sheet.skipped) + sheet.sections
        outcome.sections = sheet.sections
        outcome.skipped = len(sheet.skipped)
        outcome.items_skipped = [{"row": line, "error": why} for line, why in sheet.skipped]
        catalog = await self._uow.items.by_articles({row.article for row in sheet.rows})
        seen: dict[str, int] = {}
        for row in sheet.rows:
            key = article_key(row.article)
            if key in seen:
                outcome.warnings.append(
                    f"Артикул {row.article} повторюється в рядках {seen[key]} і {row.line}"
                )
            seen.setdefault(key, row.line)
            brand = row.brand or source_brand
            item = catalog.get(key)
            if item is None:
                outcome.created += 1
                outcome.items_created.append(_summary(row))
                new = _new_item(row, brand, source_id)
                catalog[key] = self._uow.items.add(new) if apply else new
                continue
            changes = _changes(item, row, brand)
            if changes:
                outcome.updated += 1
                outcome.items_updated.append({**_summary(row), "fields": sorted(changes)})
            else:
                outcome.unchanged += 1
            if apply:
                for name, value in changes.items():
                    setattr(item, name, value)
                item.catalog_source_id = source_id
                item.missing_from_source_at = None

    async def _mark_missing(
        self, outcome: ImportOutcome, sheet: ParsedSheet, source_id: int
    ) -> None:
        present = {article_key(row.article) for row in sheet.rows}
        owned = await self._uow.catalog_sources.items_of(source_id)
        gone = [item for item in owned if article_key(item.article) not in present]
        if not gone:
            return
        limit = settings.CATALOG_MISSING_MAX_RATIO * len(owned)
        suspicious = len(owned) >= settings.CATALOG_MISSING_MIN_ITEMS and len(gone) > limit
        if not present or suspicious:
            outcome.warnings.append(
                f"У таблиці немає {len(gone)} з {len(owned)} товарів джерела: "
                "схоже на помилку зіставлення, позначку «немає в прайсі» не ставили"
            )
            return
        now = datetime.now(UTC)
        for item in gone:
            if item.missing_from_source_at is None:
                item.missing_from_source_at = now
            outcome.missing += 1

    async def _dominant_brand(self, rows: list[list[str]], column_map: dict) -> str | None:
        try:
            sheet = parse_sheet(rows, column_map)
        except MappingError:
            return None
        items = await self._uow.items.by_articles({row.article for row in sheet.rows})
        brands = Counter(item.brand for item in items.values() if item.brand)
        return brands.most_common(1)[0][0] if brands else None

    @staticmethod
    def _record(source: CatalogSource, outcome: ImportOutcome) -> None:
        source.last_import_at = datetime.now(UTC)
        source.last_result = outcome.as_dict()

    @staticmethod
    def _name(name: str) -> str:
        cleaned = (name or "").strip()
        if not cleaned:
            raise UnprocessableError("Вкажіть назву джерела")
        return cleaned[:100]


def _inspection(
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


def _legacy_sheets() -> list[tuple[str, str]]:
    source = settings.GOOGLE_SHEET_NAMES or settings.GOOGLE_SHEET_NAME or ""
    names = [s.strip() for s in source.split(",") if s.strip()] or [""]
    gids = [s.strip() for s in (settings.GOOGLE_SHEET_GIDS or "").split(",") if s.strip()]
    return [(name, gids[i] if i < len(gids) else "") for i, name in enumerate(names)]


def _legacy_mapping(rows: list[list[str]]) -> dict:
    header_index = detect_header_line(rows) or 0
    headers = rows[header_index] if rows else []
    mapping = detect_mapping(headers)
    if "article" not in mapping and headers:
        wacom = next((i for i, h in enumerate(headers) if "WACOM" in h.upper()), 0)
        mapping["article"] = column_ref(headers, wacom)
    if "name" not in mapping and len(headers) > 1:
        mapping["name"] = column_ref(headers, 1)
    return mapping
