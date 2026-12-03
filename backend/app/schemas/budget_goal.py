"""Pydantic schemas for Smart Budgets & Financial Goals."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class BudgetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=120)
    period_type: str = Field(default="monthly", pattern="^(monthly|weekly)$")
    amount_limit: float = Field(gt=0)
    alert_threshold_pct: int = Field(default=80, ge=10, le=100)
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class BudgetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    category: Optional[str] = Field(default=None, min_length=1, max_length=120)
    period_type: Optional[str] = Field(default=None, pattern="^(monthly|weekly)$")
    amount_limit: Optional[float] = Field(default=None, gt=0)
    alert_threshold_pct: Optional[int] = Field(default=None, ge=10, le=100)
    is_active: Optional[bool] = None


class BudgetStatusItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    period_type: str
    amount_limit: float
    actual_spent: float
    remaining: float
    utilization_pct: float
    alert_threshold_pct: int
    is_active: bool
    is_over_budget: bool
    is_near_limit: bool
    predicted_period_spend: Optional[float] = None
    overspending_risk_label: Optional[str] = None
    ml_data_sufficiency: str = "sufficient"
    created_at: datetime


class GoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    category: str = Field(default="Savings", max_length=80)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0.0, ge=0)
    target_date: date
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")
    notes: Optional[str] = None


class GoalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=140)
    category: Optional[str] = Field(default=None, max_length=80)
    target_amount: Optional[float] = Field(default=None, gt=0)
    current_amount: Optional[float] = Field(default=None, ge=0)
    target_date: Optional[date] = None
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    status: Optional[str] = Field(default=None, pattern="^(active|completed|paused)$")
    notes: Optional[str] = None


class GoalContributeRequest(BaseModel):
    amount: float = Field(gt=0)
    note: Optional[str] = Field(default=None, max_length=255)


class GoalContributionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    note: Optional[str] = None
    contributed_at: datetime


class GoalResponse(BaseModel):
    id: int
    name: str
    category: str
    target_amount: float
    current_amount: float
    remaining_amount: float
    progress_pct: float
    target_date: date
    months_remaining: int
    required_monthly_savings: float
    estimated_completion_date: Optional[date] = None
    ml_projected_monthly_savings: Optional[float] = None
    ml_projection_status: str
    priority: str
    status: str
    notes: Optional[str] = None
    contributions: List[GoalContributionResponse] = []
    created_at: datetime
