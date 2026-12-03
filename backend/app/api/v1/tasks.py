from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, status

from app.api.current_user import get_current_active_superuser, get_current_user
from app.api.deps import get_task_service
from app.core.config import settings
from app.domain.models.user import User
from app.schemas.task import (
    ImportResult,
    OldestLinkInfo,
    ScheduleItemOut,
    ScheduleOut,
    ScrapeProgress,
    TaskOut,
)
from app.services.scrape_progress import RUN_ID_PATTERN
from app.services.scrape_progress import ScrapeProgress as RedisScrapeProgress
from app.services.task_service import TaskService
from app.tasks.schedule import beat_overview

router = APIRouter()


@router.get("/", response_model=list[TaskOut])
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
    progress = RedisScrapeProgress()
    return ScheduleOut(
        beat_active=not progress.refresh_progress().active,
        refresh_skips=progress.refresh_skips(),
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
async def import_catalog(
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
):
    task, summary = await service.import_catalog(current_user.id)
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
async def get_scrape_progress(
    run_id: str | None = Query(None, pattern=RUN_ID_PATTERN),
    current_user: User = Depends(get_current_user),
):
    progress = RedisScrapeProgress()
    if run_id:
        total, done = progress.read(run_id)
        return ScrapeProgress(total=total, done=done, active=total > done)
    state = progress.refresh_progress()
    started = (
        datetime.fromtimestamp(state.started_at, UTC)
        if state.unfinished and state.started_at
        else None
    )
    return ScrapeProgress(
        total=state.total,
        done=state.done,
        active=state.active,
        started_at=started,
        auto_reset_at=started + timedelta(seconds=settings.REFRESH_MAX_RUN_SECONDS)
        if started
        else None,
    )


@router.post("/refresh/reset", response_model=ScrapeProgress)
async def reset_stuck_refresh(
    current_user: User = Depends(get_current_active_superuser),
    service: TaskService = Depends(get_task_service),
):
    abandoned = service.reset_stuck_refresh()
    return ScrapeProgress(total=abandoned.total, done=abandoned.done, active=False)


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
