from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from app.core.config import settings
from app.domain.models.item import ScrapingTask
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError
from app.services.google_sheets_service import GoogleSheetsService, configured_sheets
from app.services.scrape_queue import ScrapeQueue


@dataclass(frozen=True)
class OldestLink:
    item_name: str
    partner_name: str
    url: str
    last_checked: datetime


@dataclass(frozen=True)
class PriceCheckStatus:
    total_links: int
    last_price_check: Optional[datetime]
    oldest_price_check: Optional[datetime]
    oldest_link: Optional[OldestLink]


@dataclass
class ImportSummary:
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)
    items_created: list = field(default_factory=list)
    items_updated: list = field(default_factory=list)
    items_skipped: list = field(default_factory=list)

    def add(self, result: dict) -> None:
        self.total_rows += result["total_rows"]
        self.created += result["created"]
        self.updated += result["updated"]
        self.skipped += result["skipped"]
        self.errors.extend(result["errors"])
        self.items_created.extend(result["items_created"])
        self.items_updated.extend(result["items_updated"])
        self.items_skipped.extend(result["items_skipped"])


class TaskService:
    def __init__(self, uow: UnitOfWork, queue: ScrapeQueue, sheets_factory=GoogleSheetsService):
        self._uow = uow
        self._queue = queue
        self._sheets_factory = sheets_factory

    async def list(self, skip: int, limit: int) -> List[ScrapingTask]:
        return await self._uow.tasks.recent(skip, limit)

    async def get(self, task_id: int, user_id: int) -> ScrapingTask:
        task = await self._uow.tasks.get_by_id(task_id)
        if not task or task.created_by_id != user_id:
            raise NotFoundError("Task not found")
        return task

    async def delete(self, task_id: int, user) -> None:
        task = await self._uow.tasks.get_by_id(task_id)
        is_admin = user.is_staff or user.is_superuser
        if not task or (task.created_by_id != user.id and not is_admin):
            raise NotFoundError("Task not found")
        await self._uow.tasks.remove(task)
        await self._uow.commit()

    async def price_check_status(self) -> PriceCheckStatus:
        total_links = await self._uow.links.count_active()
        latest, oldest = await self._uow.prices.check_bounds()

        oldest_link = None
        if oldest:
            row = await self._uow.prices.checked_at(oldest)
            if row:
                price, item_name, partner_name = row
                url = await self._uow.links.first_active_url(price.item_id, price.partner_id)
                oldest_link = OldestLink(item_name, partner_name, url or "", oldest)
        return PriceCheckStatus(total_links, latest, oldest, oldest_link)

    async def queue_refresh_all(self, user_id: int) -> ScrapingTask:
        task = self._uow.tasks.add(
            ScrapingTask(
                name="Scrape all tracked URLs", url="all", status="running", created_by_id=user_id
            )
        )
        await self._uow.commit()
        await self._uow.refresh(task)
        self._queue.refresh_all(task.id)
        return task

    async def import_sheets(
        self, sheet_id: str, sheet_names: str, user_id: int
    ) -> Tuple[ScrapingTask, ImportSummary]:
        """Import catalog items; the task row records the outcome even when the import fails."""
        task = self._uow.tasks.add(
            ScrapingTask(
                name="Import from Google Sheets",
                url=sheet_id or "config",
                status="running",
                created_by_id=user_id,
            )
        )
        await self._uow.commit()
        task_id = task.id

        summary = ImportSummary()
        try:
            sheets = self._sheets_factory(self._uow)
            target = sheet_id or settings.GOOGLE_SHEET_ID
            for sheet_name, gid in configured_sheets(sheet_names):
                summary.add(
                    await sheets.import_items(sheet_id=target, sheet_name=sheet_name, gid=gid)
                )
        except Exception as exc:
            await self._uow.rollback()
            failed = await self._uow.tasks.get_by_id(task_id)
            failed.status = "failed"
            failed.error_message = str(exc)[:500]
            failed.completed_at = datetime.now(timezone.utc)
            await self._uow.commit()
            raise ConflictError(str(exc)) from exc

        task = await self._uow.tasks.get_by_id(task_id)
        task.status = "completed"
        task.items_found = summary.created + summary.updated
        task.completed_at = datetime.now(timezone.utc)
        task.details_json = {
            "items_created": summary.items_created,
            "items_updated": summary.items_updated,
            "items_skipped": summary.items_skipped,
            "errors": summary.errors[:20],
        }
        await self._uow.commit()
        return task, summary
