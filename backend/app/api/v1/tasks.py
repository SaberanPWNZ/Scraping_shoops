from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner
from app.domain.models.user import User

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

    class Config:
        from_attributes = True


class TaskCreate(BaseModel):
    name: str
    url: str = ""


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


@router.get("/", response_model=List[TaskOut])
async def list_tasks(
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ScrapingTask).order_by(ScrapingTask.created_at.desc()).offset(skip).limit(limit)
    )
    return list(result.scalars().all())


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


@router.get("/schedule", response_model=ScheduleOut)
async def get_schedule(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    schedules = [
        ScheduleItemOut(
            name="Оновлення цін партнерів", task="refresh_all_tracked_urls", schedule="Щогодини"
        ),
        ScheduleItemOut(
            name="Синхронізація Google Sheets", task="sync_sheets_from_env", schedule="Кожні 10 хв"
        ),
        ScheduleItemOut(name="Звіт демпінг", task="send_dumping_report", schedule="Щодня о 8:00"),
    ]

    link_count_result = await db.execute(
        select(func.count(ItemPartnerLink.id)).where(ItemPartnerLink.is_active.is_(True))
    )
    total_links = link_count_result.scalar() or 0

    last_check_result = await db.execute(select(func.max(ItemPrice.last_checked)))
    last_price_check = last_check_result.scalar()

    oldest_check_result = await db.execute(select(func.min(ItemPrice.last_checked)))
    oldest_price_check = oldest_check_result.scalar()

    oldest_link = None
    if oldest_price_check:
        oldest_row = await db.execute(
            select(ItemPrice, Item.name, Partner.name)
            .join(Item, Item.id == ItemPrice.item_id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(ItemPrice.last_checked == oldest_price_check)
            .limit(1)
        )
        row = oldest_row.first()
        if row:
            price_obj, item_name, partner_name = row
            link_result = await db.execute(
                select(ItemPartnerLink.partner_url)
                .where(
                    ItemPartnerLink.item_id == price_obj.item_id,
                    ItemPartnerLink.partner_id == price_obj.partner_id,
                    ItemPartnerLink.is_active.is_(True),
                )
                .limit(1)
            )
            link_url = link_result.scalar() or ""
            oldest_link = OldestLinkInfo(
                item_name=item_name,
                partner_name=partner_name,
                url=link_url,
                last_checked=oldest_price_check,
            )

    import redis as _redis

    _r_kwargs = {"host": settings.REDIS_HOST, "port": settings.REDIS_PORT, "db": 0}
    if settings.REDIS_PASSWORD:
        _r_kwargs["password"] = settings.REDIS_PASSWORD
    r = _redis.Redis(**_r_kwargs)
    try:
        beat_active = r.exists("refresh_all_lock") == 0
    except Exception:
        beat_active = True
    finally:
        r.close()

    return ScheduleOut(
        beat_active=beat_active,
        schedules=schedules,
        total_links=total_links,
        last_price_check=last_price_check,
        oldest_price_check=oldest_price_check,
        oldest_link=oldest_link,
    )


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await db.get(ScrapingTask, task_id)
    if not task or task.created_by_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.post("/import-sheets", response_model=ImportResult)
async def import_from_sheets(
    body: ImportSheetsIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = ScrapingTask(
        name="Import from Google Sheets",
        url=body.sheet_id or "config",
        status="running",
        created_by_id=current_user.id,
    )
    db.add(task)
    await db.flush()

    try:
        from app.services.google_sheets_service import GoogleSheetsService
        from app.core.config import settings as _settings

        service = GoogleSheetsService(db)

        sheet_id = body.sheet_id or _settings.GOOGLE_SHEET_ID
        if body.sheet_name:
            sheet_names = [s.strip() for s in body.sheet_name.split(",") if s.strip()]
        else:
            sheet_names = [
                s.strip()
                for s in (_settings.GOOGLE_SHEET_NAMES or _settings.GOOGLE_SHEET_NAME or "").split(
                    ","
                )
                if s.strip()
            ] or [""]

        gids = [s.strip() for s in (_settings.GOOGLE_SHEET_GIDS or "").split(",") if s.strip()]
        pairs = [(name, gids[i] if i < len(gids) else "") for i, name in enumerate(sheet_names)]

        aggregated: dict = {
            "total_rows": 0,
            "created": 0,
            "updated": 0,
            "skipped": 0,
            "errors": [],
            "items_created": [],
            "items_updated": [],
            "items_skipped": [],
        }

        for sheet_name, gid in pairs:
            result = await service.import_items(sheet_id=sheet_id, sheet_name=sheet_name, gid=gid)
            aggregated["total_rows"] += result["total_rows"]
            aggregated["created"] += result["created"]
            aggregated["updated"] += result["updated"]
            aggregated["skipped"] += result["skipped"]
            aggregated["errors"].extend(result["errors"])
            aggregated["items_created"].extend(result["items_created"])
            aggregated["items_updated"].extend(result["items_updated"])
            aggregated["items_skipped"].extend(result["items_skipped"])

        task.status = "completed"
        task.items_found = aggregated["created"] + aggregated["updated"]
        task.completed_at = datetime.now(timezone.utc)
        task.details_json = {
            "items_created": aggregated["items_created"],
            "items_updated": aggregated["items_updated"],
            "items_skipped": aggregated["items_skipped"],
            "errors": aggregated["errors"][:20],
        }
        await db.commit()

        return ImportResult(
            task_id=task.id,
            total_rows=aggregated["total_rows"],
            created=aggregated["created"],
            updated=aggregated["updated"],
            skipped=aggregated["skipped"],
            errors=aggregated["errors"][:20],
        )
    except Exception as e:
        await db.rollback()
        task.status = "failed"
        task.error_message = str(e)[:500]
        task.completed_at = datetime.now(timezone.utc)
        await db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))


@router.post("/scrape-all", response_model=TaskOut)
async def scrape_all_tracked(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = ScrapingTask(
        name="Scrape all tracked URLs",
        url="all",
        status="running",
        created_by_id=current_user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    from app.tasks.worker import refresh_all_tracked_urls

    refresh_all_tracked_urls.delay(task_id=task.id)

    return task


class ScrapeProgress(BaseModel):
    total: int
    done: int
    active: bool


@router.get("/scrape-progress", response_model=ScrapeProgress)
async def get_scrape_progress(
    current_user: User = Depends(get_current_user),
):
    import redis as _redis

    _r_kwargs = {"host": settings.REDIS_HOST, "port": settings.REDIS_PORT, "db": 0}
    if settings.REDIS_PASSWORD:
        _r_kwargs["password"] = settings.REDIS_PASSWORD
    r = _redis.Redis(**_r_kwargs)
    try:
        total = int(r.get("scrape_progress_total") or 0)
        done = int(r.get("scrape_progress_done") or 0)
        active = r.exists("refresh_all_lock") == 1
    except Exception:
        total = 0
        done = 0
        active = False
    finally:
        r.close()
    return ScrapeProgress(total=total, done=done, active=active)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await db.get(ScrapingTask, task_id)
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    await db.delete(task)
    await db.commit()
