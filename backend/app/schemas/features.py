"""Pydantic schemas for Receipts, Subscriptions, Chat, Voice, Investments, Notifications, Admin."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReceiptLineItem(BaseModel):
    name: str
    amount: float


class ReceiptConfirmRequest(BaseModel):
    merchant: str = Field(min_length=1, max_length=140)
    date: date
    total_amount: float = Field(gt=0)
    tax_amount: Optional[float] = Field(default=0.0, ge=0)
    category: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=255)


class SubscriptionUpdateRequest(BaseModel):
    user_confirmed: bool
    is_active: Optional[bool] = None
    category: Optional[str] = Field(default=None, max_length=120)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[int] = None


class InvestmentCalcRequest(BaseModel):
    calc_type: str = Field(pattern="^(sip|lumpsum|compound|goal)$")
    monthly_investment: Optional[float] = Field(default=None, gt=0)
    principal: Optional[float] = Field(default=None, ge=0)
    target_amount: Optional[float] = Field(default=None, gt=0)
    annual_rate_pct: float = Field(gt=0, le=50)
    years: int = Field(ge=1, le=50)
    compounding_frequency: int = Field(default=12, ge=1, le=365)


class AdminResetPasswordRequest(BaseModel):
    password: str = Field(min_length=6, max_length=128)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
