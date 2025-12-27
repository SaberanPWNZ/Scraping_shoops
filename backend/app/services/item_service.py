"""Item service"""
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from app.domain.models.item import Item, ItemPrice
from app.domain.schemas.item import ItemCreate, ItemUpdate
from app.infrastructure.repositories.item_repository import ItemRepository, ItemPriceRepository


class ItemService:
    """Item service with business logic"""
    
    def __init__(self, db: AsyncSession):
        self.repository = ItemRepository(db)
        self.price_repository = ItemPriceRepository(db)
        self.db = db
    
    async def create_item(self, item_data: ItemCreate) -> Item:
        """Create a new item"""
        item_dict = item_data.model_dump()
        item = await self.repository.create(item_dict)
        return item
    
    async def get_item(self, item_id: int) -> Optional[Item]:
        """Get item by ID"""
        item = await self.repository.get_by_id(item_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        return item
    
    async def get_item_with_prices(self, item_id: int) -> Optional[Item]:
        """Get item with prices"""
        item = await self.repository.get_with_prices(item_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        return item
    
    async def update_item(self, item_id: int, item_data: ItemUpdate) -> Item:
        """Update item"""
        item = await self.repository.get_by_id(item_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        
        update_dict = item_data.model_dump(exclude_unset=True)
        updated_item = await self.repository.update(item_id, update_dict)
        return updated_item
    
    async def delete_item(self, item_id: int) -> bool:
        """Delete item"""
        item = await self.repository.get_by_id(item_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        
        return await self.repository.delete(item_id)
    
    async def list_items(self, skip: int = 0, limit: int = 100) -> List[Item]:
        """List all items"""
        return await self.repository.get_all(skip=skip, limit=limit)
    
    async def search_items(self, name: str, limit: int = 10) -> List[Item]:
        """Search items by name"""
        return await self.repository.search_by_name(name, limit=limit)
    
    async def get_item_by_article(self, article: str) -> Optional[Item]:
        """Get item by article"""
        return await self.repository.get_by_article(article)
