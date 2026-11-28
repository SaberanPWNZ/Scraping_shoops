import csv
import io
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import httpx

from app.core.config import settings
from app.domain.models.item import Item, article_key
from app.infrastructure.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

# Without it a concurrent import (beat + manual) hits the unique article index and fails whole.
CATALOG_IMPORT_LOCK = 7_340_001

_ARTICLE_COL = "ГРАФІЧНІ ПЛАНШЕТИ WACOM        "

_WACOM_ARTICLE_PREFIXES = (
    "ACK",
    "ACP",
    "CTL",
    "CTH",
    "CDS",
    "DTK",
    "DTH",
    "DTC",
    "PTH",
    "PTZ",
    "KP",
    "LP",
    "PHO",
    "FUZ",
    "EC",
    "DTHW",
    "CIS",
    "ETK",
)

_WACOM_EAN_PREFIX = "4949268"


def configured_sheets(sheet_names: str = "") -> list[tuple]:
    names_source = sheet_names or settings.GOOGLE_SHEET_NAMES or settings.GOOGLE_SHEET_NAME or ""
    names = [s.strip() for s in names_source.split(",") if s.strip()] or [""]
    gids = [s.strip() for s in (settings.GOOGLE_SHEET_GIDS or "").split(",") if s.strip()]
    return [(name, gids[i] if i < len(gids) else "") for i, name in enumerate(names)]


def build_csv_url(sheet_id: str, sheet_name: str = "", gid: str = "") -> str:
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    if gid:
        url += f"&gid={gid}"
    elif sheet_name:
        url += f"&sheet={sheet_name}"
    return url


def parse_csv(text: str) -> list[dict[str, str]]:
    """Rows of the sheet; a leading title row (dates, a single caption) is skipped."""
    lines = text.splitlines(keepends=True)
    if lines:
        first_row = next(csv.reader([lines[0]]))
        non_trivial = [
            c for c in first_row if c.strip() and not re.match(r"^[\d./\s]+$", c.strip())
        ]
        if len(non_trivial) < 2:
            text = "".join(lines[1:])
    return list(csv.DictReader(io.StringIO(text)))


async def fetch_sheet_rows(sheet_id: str, sheet_name: str = "", gid: str = "") -> list[dict]:
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        response = await client.get(build_csv_url(sheet_id, sheet_name, gid))
        response.raise_for_status()
    return parse_csv(response.text)


def _parse_price(value: str) -> Decimal | None:
    if not value:
        return None
    cleaned = value.replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def _get(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        val = (row.get(key) or "").strip()
        if val:
            return val
    return ""


def _detect_brand(article: str, ean: str) -> str | None:
    upper = article.upper()
    if any(upper.startswith(p) for p in _WACOM_ARTICLE_PREFIXES):
        return "Wacom"
    if ean and ean.startswith(_WACOM_EAN_PREFIX):
        return "Wacom"
    return None


@dataclass(frozen=True)
class SheetItem:
    article: str
    name: str
    availability: str
    rrp_price: Decimal | None
    warranty: str | None
    ean: str | None
    brand: str
    brand_explicit: bool
    category: str | None
    image_url: str | None
    original_url: str | None
    description: str | None

    def new_item(self) -> Item:
        return Item(
            name=self.name,
            article=self.article,
            rrp_price=self.rrp_price,
            brand=self.brand,
            category=self.category,
            ean=self.ean,
            description=self.description,
            image_url=self.image_url,
            original_url=self.original_url,
            warranty=self.warranty,
            status=self.availability or None,
        )

    def update(self, item: Item) -> None:
        """Overwrite the name; other fields only when the sheet has a value for them."""
        item.name = self.name
        if self.rrp_price is not None:
            item.rrp_price = self.rrp_price
        if self.brand_explicit:
            item.brand = self.brand
        for field in ("category", "ean", "description", "image_url", "warranty"):
            value = getattr(self, field)
            if value:
                setattr(item, field, value)
        if self.availability:
            item.status = self.availability


def parse_row(row: dict[str, str], sheet_name: str = "") -> SheetItem | None:
    """The catalog item described by a sheet row, or None for rows without article or name."""
    headers = list(row.keys())
    article_col = next(
        (k for k in headers if k.upper() == "АРТИКУЛ" or "WACOM" in k.upper() or k == _ARTICLE_COL),
        headers[0] if headers else "",
    )
    name_key = next(
        (k for k in headers if "НАЗВА" in k.upper()),
        headers[1] if len(headers) > 1 else "",
    )
    article = (row.get(article_col) or "").strip()
    name = (row.get(name_key) or "").strip()
    if not article or not name:
        return None

    ean = _get(row, "EAN Продукту", "EAN", "ean") or None
    explicit_brand = _get(row, "brand", "Brand")
    detected_brand = _detect_brand(article, ean or "")
    return SheetItem(
        article=article,
        name=name,
        availability=_get(row, "НАЯВНІСТЬ", "Наявність", "availability", "Availability"),
        rrp_price=_parse_price(_get(row, "RRP(грн)", "RRP", "Роздріб", "rrp_price", "price")),
        warranty=_get(row, "Гар, місяців", "Гарантія", "warranty", "Warranty") or None,
        ean=ean,
        brand=detected_brand or explicit_brand or sheet_name.strip() or "Wacom",
        brand_explicit=bool(explicit_brand) or bool(detected_brand),
        category=_get(row, "category", "Category") or None,
        image_url=_get(row, "image_url", "Image") or None,
        original_url=_get(row, "url", "URL") or None,
        description=_get(row, "description", "Description") or None,
    )


class GoogleSheetsService:
    def __init__(self, uow: UnitOfWork, fetch_rows: Callable = fetch_sheet_rows):
        self._uow = uow
        self._fetch_rows = fetch_rows

    async def import_items(self, sheet_id: str = "", sheet_name: str = "", gid: str = "") -> dict:
        sheet_id = sheet_id or settings.GOOGLE_SHEET_ID
        if not sheet_name and not gid:
            sheet_name = (settings.GOOGLE_SHEET_NAME or "").split(",")[0].strip()
        if not sheet_id:
            raise ValueError("Google Sheet ID is not configured")

        rows = await self._fetch_rows(sheet_id, sheet_name, gid)
        parsed = []
        errors: list[str] = []
        items_skipped: list = []
        skipped = 0
        for line, row in enumerate(rows, start=2):
            try:
                sheet_item = parse_row(row, sheet_name)
            except Exception as exc:
                errors.append(f"Row {line}: {exc}")
                items_skipped.append({"row": line, "error": str(exc)})
                skipped += 1
                continue
            if sheet_item is None:
                skipped += 1
                continue
            parsed.append(sheet_item)

        await self._uow.advisory_lock(CATALOG_IMPORT_LOCK)
        catalog = await self._uow.items.by_articles({p.article for p in parsed})
        items_created: list = []
        items_updated: list = []
        for sheet_item in parsed:
            summary = {"article": sheet_item.article, "name": sheet_item.name}
            key = article_key(sheet_item.article)
            existing = catalog.get(key)
            if existing:
                sheet_item.update(existing)
                items_updated.append(summary)
            else:
                catalog[key] = self._uow.items.add(sheet_item.new_item())
                items_created.append(summary)

        await self._uow.commit()
        return {
            "total_rows": len(rows),
            "created": len(items_created),
            "updated": len(items_updated),
            "skipped": skipped,
            "errors": errors[:20],
            "items_created": items_created,
            "items_updated": items_updated,
            "items_skipped": items_skipped,
        }


async def sync_configured_sheets(uow_factory=UnitOfWork) -> None:
    async with uow_factory() as uow:
        service = GoogleSheetsService(uow)
        for sheet_name, gid in configured_sheets():
            try:
                result = await service.import_items(
                    sheet_id=settings.GOOGLE_SHEET_ID, sheet_name=sheet_name, gid=gid
                )
            except Exception as exc:
                await uow.rollback()
                logger.error("Sheets sync failed for sheet=%s: %s", sheet_name or "default", exc)
                continue
            logger.info(
                "Sheets sync complete [%s]: created=%s updated=%s skipped=%s errors=%s",
                sheet_name or "default",
                result["created"],
                result["updated"],
                result["skipped"],
                len(result["errors"]),
            )
