"""Pydantic schemas for Transactions."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TransactionCreate(BaseModel):
    type: str = Field(pattern="^(income|expense)$")
    category: Optional[str] = Field(default=None, max_length=120)
    description: str = Field(min_length=1, max_length=255)
    merchant: Optional[str] = Field(default=None, max_length=120)
    amount: float = Field(gt=0)
    date: date
    is_recurring: bool = False

    @field_validator("description")
    @classmethod
    def strip_desc(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Description cannot be empty")
        return cleaned


class TransactionUpdate(BaseModel):
    type: Optional[str] = Field(default=None, pattern="^(income|expense)$")
    category: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, min_length=1, max_length=255)
    merchant: Optional[str] = Field(default=None, max_length=120)
    amount: Optional[float] = Field(default=None, gt=0)
    date: Optional[date] = None
    is_recurring: Optional[bool] = None


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    type: str
    category: str
    description: str
    merchant: Optional[str] = None
    amount: float
    date: date
    is_recurring: bool
    category_confidence: Optional[float] = None
    receipt_id: Optional[int] = None
    created_at: datetime


class PaginatedTransactionsResponse(BaseModel):
    transactions: List[TransactionResponse]
    total: int
    pages: int
    current_page: int
    per_page: int
