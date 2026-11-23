"""Authentication endpoints"""

from html import escape

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from app.core.security import create_access_token, create_refresh_token
from app.domain.schemas.user import Token, UserCreate, UserResponse
from app.services import login_throttle
from app.services.user_service import UserService
from app.api.deps import get_user_service
from app.infrastructure.external.telegram import telegram_service

router = APIRouter()


def _client_ip(request: Request) -> str:
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "?")


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, user_service: UserService = Depends(get_user_service)):
    user = await user_service.create_user(user_data)

    name_parts = [user_data.first_name, user_data.last_name]
    name = " ".join(p for p in name_parts if p) or "—"
    phone = user_data.user_phone or "—"
    message = (
        f"👤 <b>Новий користувач зареєструвався</b>\n\n"
        f"📧 {escape(user_data.email)}\n"
        f"👤 {escape(name)}\n"
        f"📱 {escape(phone)}\n\n"
        f"Очікує підтвердження в адмін-панелі."
    )
    await telegram_service.send_to_admins(message)

    return user


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    user_service: UserService = Depends(get_user_service),
):
    """Login and get access token"""
    ip = _client_ip(request)
    wait = await login_throttle.retry_after(ip, form_data.username)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Забагато невдалих спроб входу. Спробуйте через {max(1, wait // 60)} хв.",
            headers={"Retry-After": str(wait)},
        )

    user = await user_service.authenticate_user(form_data.username, form_data.password)

    if not user:
        await login_throttle.register_failure(ip, form_data.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_approved:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="pending_approval")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    await login_throttle.reset(ip, form_data.username)
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/refresh", response_model=Token)
async def refresh_token(refresh_token: str, user_service: UserService = Depends(get_user_service)):
    """Refresh access token"""
    from app.core.security import decode_token, verify_token_type

    try:
        payload = decode_token(refresh_token)
        verify_token_type(payload, "refresh")

        user_id = int(payload.get("sub"))
        user = await user_service.get_user(user_id)

        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
            )

        # Create new tokens
        access_token = create_access_token(data={"sub": str(user.id)})
        new_refresh_token = create_refresh_token(data={"sub": str(user.id)})

        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
        }

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
