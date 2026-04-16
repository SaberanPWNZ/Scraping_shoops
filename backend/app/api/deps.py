"""API dependencies"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.services.user_service import UserService
from app.services.item_service import ItemService


async def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    """Get user service instance"""
    return UserService(db)


async def get_item_service(db: AsyncSession = Depends(get_db)) -> ItemService:
    """Get item service instance"""
    return ItemService(db)
