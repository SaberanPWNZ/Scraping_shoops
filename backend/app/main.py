"""FastAPI main application"""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.core.database import init_db, close_db
from app.core.logging_config import setup_logging
from app.core.audit_middleware import AuditMiddleware
from app.core.ip_block_middleware import IPBlockMiddleware
from app.services.errors import ServiceError

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_secure()
    await init_db()
    await _sync_ip_blocks()
    bot_task = asyncio.create_task(_start_bot())
    yield
    bot_task.cancel()
    await close_db()


async def _sync_ip_blocks() -> None:
    try:
        from app.core.database import AsyncSessionLocal
        from app.services.ip_block_service import sync_redis_from_db

        async with AsyncSessionLocal() as db:
            await sync_redis_from_db(db)
    except Exception as exc:
        import logging

        logging.getLogger(__name__).warning("Failed to sync IP blocks into Redis: %s", exc)


async def _start_bot() -> None:
    try:
        from app.infrastructure.external.telegram_bot import start_bot

        await start_bot()
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        import logging

        logging.getLogger(__name__).error("Telegram bot crashed: %s", exc)


limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rateLimitHandler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Забагато запитів. Спробуйте пізніше."},
    )


@app.exception_handler(ServiceError)
async def serviceErrorHandler(request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# CORS middleware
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


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Scraping Shops API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


# Import and include routers
from app.api.v1.router import api_router  # noqa: E402

app.include_router(api_router, prefix=settings.API_V1_PREFIX)
