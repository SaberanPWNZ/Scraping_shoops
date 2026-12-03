import asyncio
import logging
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import PureWindowsPath

from app.domain.catalog_import import (
    PREVIEW_ROWS,
    SOURCE_FILE,
    SOURCE_GOOGLE_SHEET,
    MappingError,
    ParsedSheet,
    parse_sheet,
)
from app.domain.models.catalog import CatalogSource
from app.infrastructure.external.google_sheets import fetch_sheet_table
from app.infrastructure.external.table_files import TableFile, TableFileError, read_table_file
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.catalog_bootstrap import FetchTable, LegacySheetBootstrap
from app.services.catalog_drafts import (
    ImportOutcome,
    Inspection,
    Preview,
    SourceDraft,
    clean_draft,
    inspection,
    sheet_ref,
    source_name,
)
from app.services.catalog_sync import CatalogSync
from app.services.errors import NotFoundError, UnprocessableError

logger = logging.getLogger(__name__)

# Without it a concurrent import (beat + manual) hits the unique article index and fails whole.
CATALOG_IMPORT_LOCK = 7_340_001


class CatalogService:
    def __init__(self, uow: UnitOfWork, fetch_table: FetchTable | None = None):
        self._uow = uow
        self._fetch_table = fetch_table or fetch_sheet_table
        self._sync = CatalogSync(uow)

    async def list_sources(self) -> list[CatalogSource]:
        return await self._uow.catalog_sources.list_ordered()

    async def get(self, source_id: int) -> CatalogSource:
        source = await self._uow.catalog_sources.get_by_id(source_id)
        if not source:
            raise NotFoundError("Catalog source not found")
        return source

    async def inspect(self, url: str, gid: str = "", sheet_name: str = "") -> Inspection:
        sheet_id, gid = sheet_ref(url, gid)
        rows = await self._fetch(sheet_id, gid, sheet_name)
        return inspection(rows, sheet_id=sheet_id, gid=gid)

    async def read_table(self, content: bytes, filename: str, sheet: str = "") -> list[list[str]]:
        return (await self._read_file(content, filename, sheet)).rows

    async def inspect_file(self, content: bytes, filename: str, sheet: str = "") -> Inspection:
        table = await self._read_file(content, filename, sheet)
        return inspection(table.rows, sheet_name=table.sheet, sheets=table.sheets)

    async def preview(
        self,
        draft: SourceDraft,
        source_id: int | None = None,
        table: list[list[str]] | None = None,
    ) -> Preview:
        draft = clean_draft(draft)
        sheet = await self._parse(draft, table)
        outcome = ImportOutcome(source_id=source_id, source_name="")
        await self._sync.plan(outcome, sheet, draft.brand, source_id, apply=False)
        return Preview(outcome, sheet.header_line, sheet.headers, sheet.rows[:PREVIEW_ROWS])

    async def create(self, name: str, draft: SourceDraft, is_active: bool = True) -> CatalogSource:
        draft = clean_draft(draft)
        source = self._uow.catalog_sources.add(
            CatalogSource(name=source_name(name), is_active=is_active, **asdict(draft))
        )
        await self._uow.commit()
        await self._uow.refresh(source)
        return source

    async def update(
        self, source_id: int, name: str, draft: SourceDraft, is_active: bool
    ) -> CatalogSource:
        source = await self.get(source_id)
        draft = clean_draft(draft)
        source.name = source_name(name)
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
        try:
            sheet = await self._parse(SourceDraft.of(source), table)
            await self._uow.advisory_lock(CATALOG_IMPORT_LOCK)
            await self._sync.plan(outcome, sheet, source.brand, source_id, apply=True)
            await self._sync.mark_missing(outcome, sheet, source_id)
            _record(source, outcome)
            await self._uow.commit()
        except Exception as exc:
            await self._uow.rollback()
            outcome = ImportOutcome(source_id=source_id, source_name=name, error=str(exc)[:500])
            _record(await self.get(source_id), outcome)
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
        return await LegacySheetBootstrap(self._uow, self._fetch_table).run()

    async def _fetch(self, sheet_id: str, gid: str, sheet_name: str) -> list[list[str]]:
        try:
            return await self._fetch_table(sheet_id, gid, sheet_name)
        except Exception as exc:
            raise UnprocessableError(f"Не вдалося завантажити таблицю: {exc}") from exc

    async def _read_file(
        self, content: bytes, filename: str, sheet: str, any_single_sheet: bool = False
    ) -> TableFile:
        try:
            return await asyncio.to_thread(
                read_table_file, content, filename, sheet, any_single_sheet
            )
        except TableFileError as exc:
            raise UnprocessableError(str(exc)) from exc

    async def _parse(self, draft: SourceDraft, table: list[list[str]] | None = None) -> ParsedSheet:
        if table is None:
            table = await self._fetch(draft.sheet_id, draft.gid, draft.sheet_name)
        try:
            return parse_sheet(table, draft.column_map, draft.sections_as_category)
        except MappingError as exc:
            raise UnprocessableError(str(exc)) from exc


def _record(source: CatalogSource, outcome: ImportOutcome) -> None:
    source.last_import_at = datetime.now(UTC)
    source.last_result = outcome.as_dict()
