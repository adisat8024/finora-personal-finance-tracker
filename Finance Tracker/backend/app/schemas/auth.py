from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    pin: Optional[str] = Field(default=None, min_length=4, max_length=6)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class PinVerify(BaseModel):
    pin: str = Field(min_length=4, max_length=6)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UserPreferencesUpdate(BaseModel):
    full_name: Optional[str] = None
    theme_preference: Optional[str] = Field(default=None, pattern="^(light|dark|system)$")
    biometric_enabled: Optional[bool] = None
    pin: Optional[str] = Field(default=None, min_length=4, max_length=6)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    biometric_enabled: bool
    currency: str
    timezone: str
    theme_preference: str

    model_config = {"from_attributes": True}
