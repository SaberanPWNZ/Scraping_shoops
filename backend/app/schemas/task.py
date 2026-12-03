from datetime import datetime

from pydantic import ConfigDict

from app.schemas.common import Schema


class TaskOut(Schema):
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


class ImportResult(Schema):
    task_id: int
    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[str]


class ScheduleItemOut(Schema):
    name: str
    task: str
    schedule: str


class OldestLinkInfo(Schema):
    item_name: str
    partner_name: str
    url: str
    last_checked: datetime | None = None


class ScheduleOut(Schema):
    beat_active: bool
    refresh_skips: int = 0
    schedules: list[ScheduleItemOut]
    total_links: int
    last_price_check: datetime | None = None
    oldest_price_check: datetime | None = None
    oldest_link: OldestLinkInfo | None = None


class ScrapeProgress(Schema):
    total: int
    done: int
    active: bool
    started_at: datetime | None = None
    auto_reset_at: datetime | None = None
