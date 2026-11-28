import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserBase(BaseModel):
    email: EmailStr
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    user_phone: str | None = None
    telegram_id: str | None = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        return v

    @field_validator("user_phone")
    @classmethod
    def validate_phone(cls, v):
        if v and not re.match(r"^\+?1?\d{9,15}$", v):
            raise ValueError(
                "Phone number must be in format: '+999999999'. Up to 15 digits allowed."
            )
        return v


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    user_phone: str | None = None
    telegram_id: str | None = None
    is_active: bool | None = None


class UserInDB(UserBase):
    id: int
    is_active: bool
    is_approved: bool
    is_staff: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime
    last_login: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UserResponse(UserInDB):
    pass


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: int | None = None
