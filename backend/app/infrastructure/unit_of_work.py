"""One session per business operation; repositories share it, the caller decides when to commit."""

from typing import Callable, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import database
from app.infrastructure.repositories.item_repository import (
    ItemPartnerLinkRepository,
    ItemPriceRepository,
    ItemRepository,
    ScrapingTaskRepository,
)
from app.infrastructure.repositories.partner_repository import PartnerRepository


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
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is not None:
                await self.session.rollback()
        finally:
            await self.session.close()

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, obj) -> None:
        await self.session.refresh(obj)
