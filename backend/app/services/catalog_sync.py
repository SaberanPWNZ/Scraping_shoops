from datetime import UTC, datetime

from app.core.config import settings
from app.domain.catalog_import import CatalogRow, ParsedSheet
from app.domain.models.item import Item, article_key
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.catalog_drafts import ImportOutcome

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


class CatalogSync:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def plan(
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

    async def mark_missing(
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
