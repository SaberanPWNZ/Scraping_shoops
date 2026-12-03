import logging
from collections import Counter
from collections.abc import Awaitable, Callable

from app.core.config import settings
from app.domain.catalog_import import (
    MappingError,
    column_ref,
    detect_header_line,
    detect_mapping,
    parse_sheet,
)
from app.domain.models.catalog import CatalogSource
from app.infrastructure.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

FetchTable = Callable[[str, str, str], Awaitable[list[list[str]]]]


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


class LegacySheetBootstrap:
    def __init__(self, uow: UnitOfWork, fetch_table: FetchTable):
        self._uow = uow
        self._fetch_table = fetch_table

    async def run(self) -> list[CatalogSource]:
        if not settings.GOOGLE_SHEET_ID or await self._uow.catalog_sources.ever_created():
            return []
        created = []
        for sheet_name, gid in _legacy_sheets():
            try:
                rows = await self._fetch_table(settings.GOOGLE_SHEET_ID, gid, sheet_name)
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

    async def _dominant_brand(self, rows: list[list[str]], column_map: dict) -> str | None:
        try:
            sheet = parse_sheet(rows, column_map)
        except MappingError:
            return None
        items = await self._uow.items.by_articles({row.article for row in sheet.rows})
        brands = Counter(item.brand for item in items.values() if item.brand)
        return brands.most_common(1)[0][0] if brands else None
