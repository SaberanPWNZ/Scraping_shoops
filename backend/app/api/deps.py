"""API dependencies"""

from typing import AsyncIterator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.user_service import UserService
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.item_service import ItemService
from app.services.partner_service import PartnerService, ScrapeQueue
from app.tasks.queue import CeleryScrapeQueue


async def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    """Get user service instance"""
    return UserService(db)


async def get_item_service(db: AsyncSession = Depends(get_db)) -> ItemService:
    """Get item service instance"""
    return ItemService(db)


async def get_uow() -> AsyncIterator[UnitOfWork]:
    async with UnitOfWork() as uow:
        yield uow


def get_scrape_queue() -> ScrapeQueue:
    return CeleryScrapeQueue()


async def get_partner_service(
    uow: UnitOfWork = Depends(get_uow), queue: ScrapeQueue = Depends(get_scrape_queue)
) -> PartnerService:
    return PartnerService(uow, queue)
