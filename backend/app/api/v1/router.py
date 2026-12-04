import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends

from app.api.current_user import get_current_user
from app.api.deps import get_stats_service
from app.api.v1 import (
    audit,
    auth,
    catalog,
    ip_blocks,
    items,
    partners,
    subscriptions,
    tasks,
    users,
    webhooks,
)
from app.core.redis import get_redis
from app.infrastructure.unit_of_work import UnitOfWork, get_uow
from app.schemas.common import HealthOut, StatsOut
from app.services.stats_service import StatsService
from app.tasks.celery_app import celery_app

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(items.router, prefix="/items", tags=["Items"])
api_router.include_router(partners.router, prefix="/partners", tags=["Partners"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])
api_router.include_router(catalog.router, prefix="/catalog", tags=["Catalog"])
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
api_router.include_router(subscriptions.router, prefix="/subscriptions", tags=["Subscriptions"])
api_router.include_router(audit.router, prefix="/admin/audit-logs", tags=["Admin"])
api_router.include_router(ip_blocks.router, prefix="/admin/ip-blocks", tags=["Admin"])


@api_router.get("/health", response_model=HealthOut)
async def health_check(uow: UnitOfWork = Depends(get_uow)):
    status_map: dict = {"api": True}

    try:
        await uow.ping()
        status_map["database"] = True
    except Exception:
        status_map["database"] = False

    def _check_redis() -> bool:
        r = get_redis(socket_timeout=1)
        r.ping()
        r.close()
        return True

    def _check_celery() -> bool:
        insp = celery_app.control.inspect(timeout=1)
        workers = insp.active_queues() or {}
        return len(workers) > 0

    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=2) as pool:
        redis_fut = loop.run_in_executor(pool, _check_redis)
        celery_fut = loop.run_in_executor(pool, _check_celery)

        try:
            status_map["redis"] = await asyncio.wait_for(redis_fut, timeout=2)
        except Exception:
            status_map["redis"] = False

        try:
            status_map["celery"] = await asyncio.wait_for(celery_fut, timeout=2)
        except Exception:
            status_map["celery"] = False

    status_map["healthy"] = all(status_map.values())
    return status_map


@api_router.get("/stats", response_model=StatsOut)
async def get_stats(
    service: StatsService = Depends(get_stats_service),
    current_user=Depends(get_current_user),
):
    return await service.dashboard()
