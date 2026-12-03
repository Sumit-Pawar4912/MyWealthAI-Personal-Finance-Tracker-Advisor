"""Pydantic schemas for Authentication, Profile, and Preferences."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    first_name: str = Field(default="", max_length=120)
    last_name: str = Field(default="", max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    first_name: Optional[str] = Field(default=None, max_length=120)
    last_name: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class UserPreferencesUpdate(BaseModel):
    theme: Optional[str] = Field(default=None, pattern="^(light|dark|system)$")
    currency: Optional[str] = Field(default=None, max_length=10)
    monthly_savings_target_pct: Optional[float] = Field(default=None, ge=0, le=95)
    email_alerts_enabled: Optional[bool] = None
    anomaly_alerts_enabled: Optional[bool] = None
    budget_alerts_enabled: Optional[bool] = None
    subscription_alerts_enabled: Optional[bool] = None
    voice_auto_play: Optional[bool] = None


class UserPreferencesResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    theme: str
    currency: str
    monthly_savings_target_pct: float
    email_alerts_enabled: bool
    anomaly_alerts_enabled: bool
    budget_alerts_enabled: bool
    subscription_alerts_enabled: bool
    voice_auto_play: bool


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    first_name: str
    last_name: str
    phone: Optional[str] = None
    is_admin: bool
    created_at: datetime


class AuthResponse(BaseModel):
    message: str
    token: str
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
