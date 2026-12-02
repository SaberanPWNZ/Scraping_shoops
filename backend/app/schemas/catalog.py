from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.catalog_import import CATALOG_FIELDS


class CatalogFieldOut(BaseModel):
    key: str
    label: str
    required: bool


class CatalogSourceIn(BaseModel):
    kind: Literal["google_sheet", "file"] = "google_sheet"
    sheet_id: str = Field("", max_length=500)
    gid: str = Field("", max_length=50)
    sheet_name: str = Field("", max_length=100)
    brand: str | None = Field(None, max_length=100)
    column_map: dict[str, str] = Field(default_factory=dict)
    sections_as_category: bool = True


class CatalogSourceSave(CatalogSourceIn):
    name: str = Field(..., max_length=100)
    is_active: bool = True


class CatalogSourceOut(BaseModel):
    id: int
    name: str
    kind: str
    sheet_id: str
    gid: str
    sheet_name: str
    file_name: str | None
    brand: str | None
    column_map: dict[str, str]
    sections_as_category: bool
    is_active: bool
    last_import_at: datetime | None
    last_result: dict | None

    model_config = {"from_attributes": True}


class InspectIn(BaseModel):
    url: str = Field(..., max_length=500)
    gid: str = Field("", max_length=50)
    sheet_name: str = Field("", max_length=100)


class InspectOut(BaseModel):
    sheet_id: str
    gid: str
    rows: list[list[str]]
    header_line: int | None
    column_map: dict[str, str]
    fields: list[CatalogFieldOut]
    sheet_name: str = ""
    sheets: list[str] = Field(default_factory=list)

    @classmethod
    def from_inspection(cls, inspection) -> "InspectOut":
        return cls(
            sheet_id=inspection.sheet_id,
            gid=inspection.gid,
            rows=inspection.rows,
            header_line=inspection.header_line,
            column_map=inspection.column_map,
            fields=catalog_fields(),
            sheet_name=inspection.sheet_name,
            sheets=inspection.sheets,
        )


class PreviewRowOut(BaseModel):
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


class ImportOutcomeOut(BaseModel):
    source_id: int | None
    source_name: str
    total_rows: int
    created: int
    updated: int
    unchanged: int
    skipped: int
    missing: int
    sections: int
    error: str | None
    warnings: list[str]
    items_skipped: list[dict]


class PreviewOut(BaseModel):
    header_line: int
    headers: list[str]
    rows: list[PreviewRowOut]
    outcome: ImportOutcomeOut

    @classmethod
    def from_preview(cls, preview) -> "PreviewOut":
        return cls(
            header_line=preview.header_line,
            headers=preview.headers,
            rows=[PreviewRowOut(**asdict(row)) for row in preview.rows],
            outcome=ImportOutcomeOut(**preview.outcome.as_dict()),
        )


def catalog_fields() -> list[CatalogFieldOut]:
    return [CatalogFieldOut(key=f.key, label=f.label, required=f.required) for f in CATALOG_FIELDS]
