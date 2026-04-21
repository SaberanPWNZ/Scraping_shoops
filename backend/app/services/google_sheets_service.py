import csv
import io
import logging
import re
from typing import List, Dict, Optional
from decimal import Decimal, InvalidOperation

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.models.item import Item

logger = logging.getLogger(__name__)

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


class GoogleSheetsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def build_csv_url(sheet_id: str, sheet_name: str = "", gid: str = "") -> str:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
        if gid:
            url += f"&gid={gid}"
        elif sheet_name:
            url += f"&sheet={sheet_name}"
        return url

    async def fetch_sheet_data(
        self, sheet_id: str, sheet_name: str = "", gid: str = ""
    ) -> List[Dict[str, str]]:
        url = self.build_csv_url(sheet_id, sheet_name, gid)
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()
        text = response.text
        lines = text.splitlines(keepends=True)
        if lines:
            first_row = next(csv.reader([lines[0]]))
            non_trivial = [
                c for c in first_row if c.strip() and not re.match(r"^[\d./\s]+$", c.strip())
            ]
            if len(non_trivial) < 2:
                text = "".join(lines[1:])
        reader = csv.DictReader(io.StringIO(text))
        return [row for row in reader]

    @staticmethod
    def _parse_price(value: str) -> Optional[Decimal]:
        if not value:
            return None
        cleaned = value.replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
        try:
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return None

    @staticmethod
    def _get(row: Dict[str, str], *keys: str) -> str:
        for key in keys:
            val = row.get(key, "").strip()
            if val:
                return val
        return ""

    @staticmethod
    def _detect_brand(article: str, ean: str) -> Optional[str]:
        upper = article.upper()
        if any(upper.startswith(p) for p in _WACOM_ARTICLE_PREFIXES):
            return "Wacom"
        if ean and ean.startswith(_WACOM_EAN_PREFIX):
            return "Wacom"
        return None

    def _extract(self, row: Dict[str, str], sheet_name: str = "") -> Optional[Dict]:
        headers = list(row.keys())
        article_key = next(
            (
                k
                for k in headers
                if k.upper() == "АРТИКУЛ" or "WACOM" in k.upper() or k == _ARTICLE_COL
            ),
            headers[0] if headers else "",
        )
        name_key = next(
            (k for k in headers if "НАЗВА" in k.upper()),
            headers[1] if len(headers) > 1 else "",
        )

        article = row.get(article_key, "").strip()
        name = row.get(name_key, "").strip()

        if not article or not name:
            return None

        ean = self._get(row, "EAN Продукту", "EAN", "ean") or None
        brand_fallback = sheet_name.strip() or "Wacom"
        explicit_brand = self._get(row, "brand", "Brand")
        detected_brand = self._detect_brand(article, ean or "")
        brand = detected_brand or explicit_brand or brand_fallback

        return {
            "article": article,
            "name": name,
            "availability": self._get(
                row, "НАЯВНІСТЬ", "Наявність", "availability", "Availability"
            ),
            "rrp_price": self._parse_price(
                self._get(row, "RRP(грн)", "RRP", "Роздріб", "rrp_price", "price")
            ),
            "warranty": self._get(row, "Гар, місяців", "Гарантія", "warranty", "Warranty") or None,
            "ean": ean,
            "brand": brand,
            "brand_explicit": bool(explicit_brand) or bool(detected_brand),
            "category": self._get(row, "category", "Category") or None,
            "image_url": self._get(row, "image_url", "Image") or None,
            "original_url": self._get(row, "url", "URL") or None,
            "description": self._get(row, "description", "Description") or None,
        }

    async def import_items(self, sheet_id: str = "", sheet_name: str = "", gid: str = "") -> Dict:
        sheet_id = sheet_id or settings.GOOGLE_SHEET_ID
        if not sheet_name and not gid:
            first = (settings.GOOGLE_SHEET_NAME or "").split(",")[0].strip()
            sheet_name = first

        if not sheet_id:
            raise ValueError("Google Sheet ID is not configured")

        rows = await self.fetch_sheet_data(sheet_id, sheet_name, gid)

        created = 0
        updated = 0
        skipped = 0
        errors: List[str] = []

        items_created: list = []
        items_updated: list = []
        items_skipped: list = []

        for i, row in enumerate(rows, start=2):
            try:
                data = self._extract(row, sheet_name)
                if data is None:
                    skipped += 1
                    continue

                result = await self.db.execute(select(Item).where(Item.article == data["article"]))
                existing = result.scalars().first()

                if existing:
                    existing.name = data["name"]
                    if data["rrp_price"] is not None:
                        existing.rrp_price = data["rrp_price"]
                    if data["brand_explicit"]:
                        existing.brand = data["brand"]
                    if data["category"]:
                        existing.category = data["category"]
                    if data["ean"]:
                        existing.ean = data["ean"]
                    if data["description"]:
                        existing.description = data["description"]
                    if data["image_url"]:
                        existing.image_url = data["image_url"]
                    if data["warranty"]:
                        existing.warranty = data["warranty"]
                    if data["availability"]:
                        existing.status = data["availability"]
                    updated += 1
                    items_updated.append({"article": data["article"], "name": data["name"]})
                else:
                    item = Item(
                        name=data["name"],
                        article=data["article"],
                        rrp_price=data["rrp_price"],
                        brand=data["brand"],
                        category=data["category"],
                        ean=data["ean"],
                        description=data["description"],
                        image_url=data["image_url"],
                        original_url=data["original_url"],
                        warranty=data["warranty"],
                        status=data["availability"] or None,
                    )
                    self.db.add(item)
                    created += 1
                    items_created.append({"article": data["article"], "name": data["name"]})

            except Exception as e:
                errors.append(f"Row {i}: {str(e)}")
                skipped += 1
                items_skipped.append({"row": i, "error": str(e)})

        await self.db.commit()

        return {
            "total_rows": len(rows),
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "errors": errors[:20],
            "items_created": items_created,
            "items_updated": items_updated,
            "items_skipped": items_skipped,
        }
