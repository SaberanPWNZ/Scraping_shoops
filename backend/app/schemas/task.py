from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TaskOut(BaseModel):
    id: int
    name: str
    url: str
    status: str
    items_found: int
    error_message: str | None = None
    details_json: dict | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ImportSheetsIn(BaseModel):
    sheet_id: str = ""
    sheet_name: str = ""


class ImportResult(BaseModel):
    task_id: int
    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[str]


class ScheduleItemOut(BaseModel):
    name: str
    task: str
    schedule: str


class OldestLinkInfo(BaseModel):
    item_name: str
    partner_name: str
    url: str
    last_checked: datetime | None = None


class ScheduleOut(BaseModel):
    beat_active: bool
    schedules: list[ScheduleItemOut]
    total_links: int
    last_price_check: datetime | None = None
    oldest_price_check: datetime | None = None
    oldest_link: OldestLinkInfo | None = None


class ScrapeProgress(BaseModel):
    total: int
    done: int
    active: bool
