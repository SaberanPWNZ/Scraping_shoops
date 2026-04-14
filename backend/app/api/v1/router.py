"""API v1 router"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.database import get_db
from app.api.v1 import auth, users, items, tracking, partners, tasks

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
        r = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, socket_timeout=2)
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
