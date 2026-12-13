from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_secret,
    verify_secret,
)
from app.models.user import User
from app.schemas.auth import (
    PinVerify,
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserPreferencesUpdate,
    UserRegister,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    if not settings.ALLOW_REGISTRATION:
        if db.bind and db.bind.dialect.name == "postgresql":
            await db.execute(text("LOCK TABLE users IN EXCLUSIVE MODE"))
        first_account = await db.execute(select(User.id).limit(1))
        if first_account.scalar_one_or_none() is not None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account registration is disabled")
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_secret(payload.password),
        hashed_pin=hash_secret(payload.pin) if payload.pin else None,
    )
    db.add(user)
    await db.flush()
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if not user or not verify_secret(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=create_refresh_token(str(user.id)),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload_in: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(payload_in.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user_id = payload.get("sub")
    if not user_id or not str(user_id).isdigit():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token subject")
    user_res = await db.execute(select(User).where(User.id == int(user_id), User.is_active.is_(True)))
    if user_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return TokenResponse(
        access_token=create_access_token(str(user_id)),
        refresh_token=create_refresh_token(str(user_id)),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/preferences", response_model=UserResponse)
async def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.theme_preference is not None:
        current_user.theme_preference = payload.theme_preference
    if payload.biometric_enabled is not None:
        current_user.biometric_enabled = payload.biometric_enabled
    if payload.pin is not None:
        current_user.hashed_pin = hash_secret(payload.pin)
    await db.flush()
    return current_user


@router.post("/verify-pin")
async def verify_pin(payload: PinVerify, current_user: User = Depends(get_current_user)):
    if not current_user.hashed_pin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="PIN not configured")
    if not verify_secret(payload.pin, current_user.hashed_pin):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid PIN")
    return {"verified": True}

