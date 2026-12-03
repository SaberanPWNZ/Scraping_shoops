import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from app.domain.models.item import ScrapingTask
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.catalog_drafts import ImportOutcome
from app.services.catalog_service import CatalogService
from app.services.errors import (
    BusyError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.services.refresh_history import reset_record
from app.services.scrape_progress import RefreshState
from app.services.scrape_queue import ScrapeQueue

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OldestLink:
    item_name: str
    partner_name: str
    url: str
    last_checked: datetime


@dataclass(frozen=True)
class PriceCheckStatus:
    total_links: int
    last_price_check: datetime | None
    oldest_price_check: datetime | None
    oldest_link: OldestLink | None


@dataclass
class ImportSummary:
    total_rows: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    items_created: list = field(default_factory=list)
    items_updated: list = field(default_factory=list)
    items_skipped: list = field(default_factory=list)

    def add(self, outcome: ImportOutcome) -> None:
        self.total_rows += outcome.total_rows
        self.created += outcome.created
        self.updated += outcome.updated
        self.skipped += outcome.skipped
        if outcome.error:
            self.errors.append(f"{outcome.source_name}: {outcome.error}")
        self.errors.extend(f"{outcome.source_name}: {w}" for w in outcome.warnings)
        self.items_created.extend(outcome.items_created)
        self.items_updated.extend(outcome.items_updated)
        self.items_skipped.extend(outcome.items_skipped)


class RefreshMonitor(Protocol):
    def refresh_progress(self) -> RefreshState: ...

    def abandon_refresh(self) -> None: ...


class TaskService:
    def __init__(
        self,
        uow: UnitOfWork,
        queue: ScrapeQueue,
        catalog_factory=CatalogService,
        refresh_monitor: RefreshMonitor | None = None,
    ):
        self._uow = uow
        self._queue = queue
        self._catalog_factory = catalog_factory
        self._refresh_monitor = refresh_monitor

    async def list(self, skip: int, limit: int) -> list[ScrapingTask]:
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

    async def reset_stuck_refresh(self, user) -> RefreshState:
        monitor = self._require_monitor()
        state = monitor.refresh_progress()
        if state.queueing:
            raise BusyError("Оновлення цін саме ставиться в чергу, спробуйте за хвилину")
        if not state.unfinished:
            raise ConflictError("Немає незавершеного планового оновлення цін")
        monitor.abandon_refresh()
        self._uow.tasks.add(
            reset_record(state, f"Скинуто вручну ({user.email})", datetime.now(UTC), user.id)
        )
        await self._uow.commit()
        return state

    async def _close_failed(self, task_id: int, error: str) -> None:
        task = await self._uow.tasks.get_by_id(task_id)
        if task:
            task.status = "failed"
            task.error_message = error
            task.completed_at = datetime.now(UTC)
            await self._uow.commit()

    def _require_monitor(self) -> RefreshMonitor:
        if not self._refresh_monitor:
            raise RuntimeError("TaskService needs a refresh monitor for this operation")
        return self._refresh_monitor

    async def queue_refresh_all(self, user_id: int) -> ScrapingTask:
        if self._refresh_monitor:
            state = self._refresh_monitor.refresh_progress()
            if state.active:
                raise BusyError(state.describe())
        task = self._uow.tasks.add(
            ScrapingTask(
                name="Scrape all tracked URLs", url="all", status="running", created_by_id=user_id
            )
        )
        await self._uow.commit()
        await self._uow.refresh(task)
        try:
            self._queue.refresh_all(task.id)
        except Exception as exc:
            logger.error("refresh all: could not reach the task queue: %s", exc)
            await self._close_failed(task.id, "Черга задач недоступна")
            raise ServiceUnavailableError(
                "Не вдалось поставити оновлення цін у чергу, спробуйте пізніше"
            ) from exc
        return task

    async def import_catalog(self, user_id: int) -> tuple[ScrapingTask, ImportSummary]:
        task = self._uow.tasks.add(
            ScrapingTask(
                name="Імпорт каталогу",
                url="catalog",
                status="running",
                created_by_id=user_id,
            )
        )
        await self._uow.commit()
        task_id = task.id

        try:
            outcomes = await self._catalog_factory(self._uow).import_all()
        except Exception:
            logger.exception("catalog import crashed")
            await self._uow.rollback()
            await self._close_failed(task_id, "Імпорт перервано через внутрішню помилку")
            raise
        summary = ImportSummary()
        for outcome in outcomes:
            summary.add(outcome)
        failed = not outcomes or all(outcome.error for outcome in outcomes)

        task = await self._uow.tasks.get_by_id(task_id)
        task.status = "failed" if failed else "completed"
        task.items_found = summary.created + summary.updated
        task.completed_at = datetime.now(UTC)
        if not outcomes:
            task.error_message = (
                "Немає активних Google-таблиць у каталозі. Файли імпортуються на сторінці «Каталог»"
            )
        elif failed:
            task.error_message = "; ".join(summary.errors)[:500]
        task.details_json = {
            "items_created": summary.items_created,
            "items_updated": summary.items_updated,
            "items_skipped": summary.items_skipped,
            "errors": summary.errors[:20],
        }
        await self._uow.commit()
        if failed:
            raise ConflictError(task.error_message)
        return task, summary
