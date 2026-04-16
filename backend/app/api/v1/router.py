"""API v1 router"""

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, text, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.api.v1 import auth, users, items, tracking, partners, tasks
from app.domain.models.item import Item, ItemPartnerLink, ItemPrice, ScrapingTask
from app.domain.models.partner import Partner

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(items.router, prefix="/items", tags=["Items"])
api_router.include_router(tracking.router, prefix="/tracking", tags=["Tracking"])
api_router.include_router(partners.router, prefix="/partners", tags=["Partners"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])


@api_router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    status_map: dict = {"api": True}

    try:
        await db.execute(text("SELECT 1"))
        status_map["database"] = True
    except Exception:
        status_map["database"] = False

    try:
        import redis

        kwargs = {
            "host": settings.REDIS_HOST,
            "port": settings.REDIS_PORT,
            "db": 0,
            "socket_timeout": 2,
        }
        if settings.REDIS_PASSWORD:
            kwargs["password"] = settings.REDIS_PASSWORD
        r = redis.Redis(**kwargs)
        r.ping()
        r.close()
        status_map["redis"] = True
    except Exception:
        status_map["redis"] = False

    try:
        from app.tasks.worker import celery_app

        insp = celery_app.control.inspect(timeout=2)
        workers = insp.active_queues() or {}
        status_map["celery"] = len(workers) > 0
    except Exception:
        status_map["celery"] = False

    status_map["healthy"] = all(status_map.values())
    return status_map


@api_router.get("/stats")
async def get_stats(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    total_items = (await db.execute(select(func.count()).select_from(Item))).scalar_one()
    active_partners = (
        await db.execute(
            select(func.count()).select_from(Partner).where(Partner.is_active.is_(True))
        )
    ).scalar_one()
    completed_tasks = (
        await db.execute(
            select(func.count()).select_from(ScrapingTask).where(ScrapingTask.status == "completed")
        )
    ).scalar_one()
    total_links = (
        await db.execute(
            select(func.count())
            .select_from(ItemPartnerLink)
            .where(ItemPartnerLink.is_active.is_(True))
        )
    ).scalar_one()
    available_items = (
        await db.execute(
            select(func.count(Item.id.distinct()))
            .select_from(Item)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .where(ItemPrice.is_available.is_(True))
        )
    ).scalar_one()
    dumping_count = (
        await db.execute(
            select(func.count())
            .select_from(ItemPrice)
            .join(Item, Item.id == ItemPrice.item_id)
            .where(
                and_(
                    ItemPrice.price < Item.rrp_price,
                    ItemPrice.is_available.is_(True),
                    Item.rrp_price.isnot(None),
                )
            )
        )
    ).scalar_one()
    return {
        "total_items": total_items,
        "active_partners": active_partners,
        "completed_tasks": completed_tasks,
        "total_links": total_links,
        "available_items": available_items,
        "dumping_count": dumping_count,
    }
