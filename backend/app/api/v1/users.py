"""User endpoints"""

from typing import List
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from app.core.dependencies import get_current_user, get_current_active_superuser
from app.domain.models.user import User
from app.domain.schemas.user import UserResponse, UserUpdate
from app.services.user_service import UserService
from app.api.deps import get_user_service

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
):
    updated_user = await user_service.update_user(current_user.id, user_data)
    return updated_user


@router.get("/pending", response_model=List[UserResponse])
async def list_pending_users(
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    return await user_service.list_pending_users()


@router.post("/{user_id}/approve", response_model=UserResponse)
async def approve_user(
    user_id: int,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    return await user_service.approve_user(user_id)


class StaffUpdate(BaseModel):
    is_staff: bool


@router.put("/{user_id}/staff", response_model=UserResponse)
async def set_user_staff(
    user_id: int,
    body: StaffUpdate,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    return await user_service.set_staff(user_id, body.is_staff)


@router.post("/{user_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
async def reject_user(
    user_id: int,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    await user_service.reject_user(user_id)


@router.get("/", response_model=List[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    return await user_service.list_users(skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    return await user_service.get_user(user_id)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_active_superuser),
    user_service: UserService = Depends(get_user_service),
):
    await user_service.delete_user(user_id)
    return None
