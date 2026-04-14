"""Authentication endpoints"""
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import create_access_token, create_refresh_token
from app.domain.schemas.user import Token, UserCreate, UserResponse
from app.services.user_service import UserService
from app.api.deps import get_user_service
from app.core.config import settings
from app.infrastructure.external.telegram import telegram_service

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    user_service: UserService = Depends(get_user_service)
):
    user = await user_service.create_user(user_data)

    name_parts = [user_data.first_name, user_data.last_name]
    name = " ".join(p for p in name_parts if p) or "—"
    phone = user_data.user_phone or "—"
    message = (
        f"👤 <b>Новий користувач зареєструвався</b>\n\n"
        f"📧 {user_data.email}\n"
        f"👤 {name}\n"
        f"📱 {phone}\n\n"
        f"Очікує підтвердження в адмін-панелі."
    )
    await telegram_service.send_to_admins(message)

    return user


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    user_service: UserService = Depends(get_user_service)
):
    """Login and get access token"""
    user = await user_service.authenticate_user(form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="pending_approval"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    
    # Create tokens
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh", response_model=Token)
async def refresh_token(
    refresh_token: str,
    user_service: UserService = Depends(get_user_service)
):
    """Refresh access token"""
    from app.core.security import decode_token, verify_token_type
    
    try:
        payload = decode_token(refresh_token)
        verify_token_type(payload, "refresh")
        
        user_id = int(payload.get("sub"))
        user = await user_service.get_user(user_id)
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Create new tokens
        access_token = create_access_token(data={"sub": str(user.id)})
        new_refresh_token = create_refresh_token(data={"sub": str(user.id)})
        
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer"
        }
    
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
