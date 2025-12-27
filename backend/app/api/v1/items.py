"""Item endpoints"""
from typing import List
from fastapi import APIRouter, Depends, Query
from app.core.dependencies import get_current_user
from app.domain.models.user import User
from app.domain.schemas.item import ItemResponse, ItemCreate, ItemUpdate
from app.services.item_service import ItemService
from app.api.deps import get_item_service

router = APIRouter()


@router.get("/", response_model=List[ItemResponse])
async def list_items(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """List all items"""
    items = await item_service.list_items(skip=skip, limit=limit)
    return items


@router.get("/search", response_model=List[ItemResponse])
async def search_items(
    name: str = Query(..., min_length=2),
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """Search items by name"""
    items = await item_service.search_items(name, limit=limit)
    return items


@router.get("/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """Get item by ID"""
    item = await item_service.get_item(item_id)
    return item


@router.post("/", response_model=ItemResponse)
async def create_item(
    item_data: ItemCreate,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """Create a new item"""
    item = await item_service.create_item(item_data)
    return item


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    item_data: ItemUpdate,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """Update an item"""
    item = await item_service.update_item(item_id, item_data)
    return item


@router.delete("/{item_id}", status_code=204)
async def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service)
):
    """Delete an item"""
    await item_service.delete_item(item_id)
    return None
