"""User service"""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
from app.domain.models.user import User
from app.domain.schemas.user import UserCreate, UserUpdate
from app.infrastructure.repositories.user_repository import UserRepository
from app.core.security import get_password_hash, verify_password


class UserService:
    """User service with business logic"""

    def __init__(self, db: AsyncSession):
        self.repository = UserRepository(db)
        self.db = db

    async def create_user(self, user_data: UserCreate) -> User:
        """Create a new user"""
        # Check if email already exists
        if await self.repository.email_exists(user_data.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Hash password
        hashed_password = get_password_hash(user_data.password)

        user_dict = user_data.model_dump(exclude={"password"})
        user_dict["password"] = hashed_password
        user_dict["is_active"] = False
        user_dict["is_approved"] = False

        user = await self.repository.create(user_dict)
        return user

    async def get_user(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return await self.repository.get_by_email(email)

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate user by email and password"""
        user = await self.repository.get_by_email(email)
        if not user:
            return None

        if not verify_password(password, user.password):
            return None

        return user

    async def update_user(self, user_id: int, user_data: UserUpdate) -> User:
        """Update user"""
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        # Check email uniqueness if email is being updated
        if user_data.email and user_data.email != user.email:
            if await self.repository.email_exists(user_data.email, exclude_id=user_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already registered",
                )

        # Update user
        update_dict = user_data.model_dump(exclude_unset=True)
        updated_user = await self.repository.update(user_id, update_dict)
        return updated_user

    async def delete_user(self, user_id: int) -> bool:
        """Delete user"""
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        return await self.repository.delete(user_id)

    async def list_users(self, skip: int = 0, limit: int = 100):
        return await self.repository.get_all(skip=skip, limit=limit)

    async def list_pending_users(self):
        from sqlalchemy import select

        result = await self.db.execute(
            select(User).where(User.is_approved.is_(False)).order_by(User.created_at.asc())
        )
        return list(result.scalars().all())

    async def approve_user(self, user_id: int) -> User:
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        updated = await self.repository.update(user_id, {"is_active": True, "is_approved": True})
        return updated

    async def set_staff(self, user_id: int, is_staff: bool) -> User:
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        return await self.repository.update(user_id, {"is_staff": is_staff})

    async def reject_user(self, user_id: int) -> None:
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        await self.repository.delete(user_id)
