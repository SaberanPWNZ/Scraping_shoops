from typing import List, Optional

from app.core.security import get_password_hash, verify_password
from app.domain.models.user import User
from app.domain.schemas.user import UserCreate, UserUpdate
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import ConflictError, NotFoundError


class UserService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def get_user(self, user_id: int) -> User:
        user = await self._uow.users.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found")
        return user

    async def create_user(self, data: UserCreate) -> User:
        if await self._uow.users.email_exists(data.email):
            raise ConflictError("Email already registered")
        user = self._uow.users.add(
            User(
                **data.model_dump(exclude={"password"}),
                password=get_password_hash(data.password),
                is_active=False,
                is_approved=False,
            )
        )
        await self._uow.commit()
        await self._uow.refresh(user)
        return user

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        user = await self._uow.users.get_by_email(email)
        if not user or not verify_password(password, user.password):
            return None
        return user

    async def update_user(self, user_id: int, data: UserUpdate) -> User:
        user = await self.get_user(user_id)
        if data.email and data.email != user.email:
            if await self._uow.users.email_exists(data.email, exclude_id=user_id):
                raise ConflictError("Email already registered")
        return await self._apply(user, data.model_dump(exclude_unset=True))

    async def delete_user(self, user_id: int) -> None:
        await self._uow.users.remove(await self.get_user(user_id))
        await self._uow.commit()

    async def list_users(self, skip: int = 0, limit: int = 100) -> List[User]:
        return await self._uow.users.get_all(skip=skip, limit=limit)

    async def list_pending_users(self) -> List[User]:
        return await self._uow.users.pending()

    async def approve_user(self, user_id: int) -> User:
        return await self._apply(
            await self.get_user(user_id), {"is_active": True, "is_approved": True}
        )

    async def set_staff(self, user_id: int, is_staff: bool) -> User:
        return await self._apply(await self.get_user(user_id), {"is_staff": is_staff})

    async def reject_user(self, user_id: int) -> None:
        await self.delete_user(user_id)

    async def _apply(self, user: User, changes: dict) -> User:
        for field, value in changes.items():
            if value is not None:
                setattr(user, field, value)
        await self._uow.commit()
        await self._uow.refresh(user)
        return user
