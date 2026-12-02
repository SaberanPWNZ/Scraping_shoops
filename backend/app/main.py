import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import REGISTRY
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.error_handlers import register_error_handlers
from app.api.metrics import ScrapeMetricsCollector
from app.api.middleware.audit import AuditMiddleware
from app.api.middleware.ip_block import IPBlockMiddleware
from app.core.config import settings
from app.core.database import close_db
from app.core.logging_config import setup_logging
from app.core.monitoring import init_monitoring
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.ip_block_service import IPBlockService

setup_logging()
init_monitoring("api")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_secure()
    await _sync_ip_blocks()
    bot_task = asyncio.create_task(_start_bot())
    yield
    bot_task.cancel()
    await close_db()


async def _sync_ip_blocks() -> None:
    try:
        async with UnitOfWork() as uow:
            await IPBlockService(uow).sync_cache()
    except Exception as exc:
        logger.warning("Failed to sync IP blocks into Redis: %s", exc)


async def _start_bot() -> None:
    try:
        from app.infrastructure.external.telegram_bot import start_bot

        await start_bot()
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        logger.error("Telegram bot crashed: %s", exc)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)


register_error_handlers(app)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuditMiddleware)
app.add_middleware(IPBlockMiddleware)

Instrumentator().instrument(app).expose(app)
REGISTRY.register(ScrapeMetricsCollector())


@app.get("/")
async def root():
    return {
        "message": "Scraping Shops API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


from app.api.v1.router import api_router  # noqa: E402

app.include_router(api_router, prefix=settings.API_V1_PREFIX)
