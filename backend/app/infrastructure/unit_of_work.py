from typing import AsyncIterator, Callable, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import database
from app.infrastructure.repositories.audit_repository import AuditLogRepository
from app.infrastructure.repositories.blocked_ip_repository import BlockedIPRepository
from app.infrastructure.repositories.item_repository import (
    ItemPartnerLinkRepository,
    ItemPriceHistoryRepository,
    ItemPriceRepository,
    ItemRepository,
    ScrapingTaskRepository,
)
from app.infrastructure.repositories.partner_repository import (
    PartnerRepository,
    ProductDataRepository,
    ProductURLRepository,
    URLMatchRepository,
)
from app.infrastructure.repositories.user_repository import UserRepository
from app.infrastructure.repositories.webhook_repository import WebhookRepository


class UnitOfWork:
    def __init__(self, session_factory: Optional[Callable[[], AsyncSession]] = None):
        self._session_factory = session_factory

    async def __aenter__(self) -> "UnitOfWork":
        factory = self._session_factory or database.AsyncSessionLocal
        self.session = factory()
        self.items = ItemRepository(self.session)
        self.prices = ItemPriceRepository(self.session)
        self.links = ItemPartnerLinkRepository(self.session)
        self.partners = PartnerRepository(self.session)
        self.tasks = ScrapingTaskRepository(self.session)
        self.item_history = ItemPriceHistoryRepository(self.session)
        self.product_urls = ProductURLRepository(self.session)
        self.product_data = ProductDataRepository(self.session)
        self.url_matches = URLMatchRepository(self.session)
        self.users = UserRepository(self.session)
        self.webhooks = WebhookRepository(self.session)
        self.audit_logs = AuditLogRepository(self.session)
        self.blocked_ips = BlockedIPRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is not None:
                await self.session.rollback()
        finally:
            await self.session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def ping(self) -> None:
        await self.session.execute(text("SELECT 1"))

    async def advisory_lock(self, key: int) -> None:
        """Serialises with other processes holding the key; released on commit or rollback."""
        await self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})

    async def rollback(self) -> None:
        await self.session.rollback()

    async def flush(self) -> None:
        await self.session.flush()

    async def refresh(self, obj) -> None:
        await self.session.refresh(obj)


async def get_uow() -> AsyncIterator[UnitOfWork]:
    """FastAPI dependency: one unit of work per request, shared by every dependency that asks."""
    async with UnitOfWork() as uow:
        yield uow
