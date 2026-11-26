from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_task_service
from app.core.dependencies import get_current_user
from app.domain.models.user import User
from app.services.scrape_progress import ScrapeProgress as RedisScrapeProgress
from app.services.task_service import TaskService
from app.tasks.schedule import beat_overview

router = APIRouter()


class TaskOut(BaseModel):
    id: int
    name: str
    url: str
    status: str
    items_found: int
    error_message: Optional[str] = None
    details_json: Optional[dict] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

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
    errors: List[str]


class ScheduleItemOut(BaseModel):
    name: str
    task: str
    schedule: str


class OldestLinkInfo(BaseModel):
    item_name: str
    partner_name: str
    url: str
    last_checked: Optional[datetime] = None


class ScheduleOut(BaseModel):
    beat_active: bool
    schedules: List[ScheduleItemOut]
    total_links: int
    last_price_check: Optional[datetime] = None
    oldest_price_check: Optional[datetime] = None
    oldest_link: Optional[OldestLinkInfo] = None


class ScrapeProgress(BaseModel):
    total: int
    done: int
    active: bool


@router.get("/", response_model=List[TaskOut])
async def list_tasks(
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    return await service.list(skip, limit)


@router.get("/schedule", response_model=ScheduleOut)
async def get_schedule(
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    status_info = await service.price_check_status()
    oldest = status_info.oldest_link
    return ScheduleOut(
        beat_active=RedisScrapeProgress().refresh_running() is not True,
        schedules=[ScheduleItemOut(**entry) for entry in beat_overview()],
        total_links=status_info.total_links,
        last_price_check=status_info.last_price_check,
        oldest_price_check=status_info.oldest_price_check,
        oldest_link=OldestLinkInfo(
            item_name=oldest.item_name,
            partner_name=oldest.partner_name,
            url=oldest.url,
            last_checked=oldest.last_checked,
        )
        if oldest
        else None,
    )


@router.post("/import-sheets", response_model=ImportResult)
async def import_from_sheets(
    body: ImportSheetsIn,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    task, summary = await service.import_sheets(body.sheet_id, body.sheet_name, current_user.id)
    return ImportResult(
        task_id=task.id,
        total_rows=summary.total_rows,
        created=summary.created,
        updated=summary.updated,
        skipped=summary.skipped,
        errors=summary.errors[:20],
    )


@router.post("/scrape-all", response_model=TaskOut)
async def scrape_all_tracked(
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    return await service.queue_refresh_all(current_user.id)


@router.get("/scrape-progress", response_model=ScrapeProgress)
async def get_scrape_progress(current_user: User = Depends(get_current_user)):
    progress = RedisScrapeProgress()
    total, done = progress.read()
    return ScrapeProgress(total=total, done=done, active=progress.refresh_running() is True)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    await service.delete(task_id, current_user)


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    return await service.get(task_id, current_user.id)
