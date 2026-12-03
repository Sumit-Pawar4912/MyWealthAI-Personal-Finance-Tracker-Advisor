"""Pydantic schemas for ML, Health Score, Forecasting, Categorization, and Anomalies."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CategorizeRequest(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    amount: Optional[float] = Field(default=None, gt=0)
    merchant: Optional[str] = Field(default=None, max_length=120)


class CategorizeFeedbackRequest(BaseModel):
    transaction_id: Optional[int] = None
    description: str = Field(min_length=1, max_length=255)
    predicted_category: Optional[str] = None
    corrected_category: str = Field(min_length=1, max_length=120)


class ForecastRequest(BaseModel):
    horizon: str = Field(default="monthly", pattern="^(weekly|monthly)$")
    periods: int = Field(default=3, ge=1, le=6)
    category: Optional[str] = None


class AnomalyDetectionRequest(BaseModel):
    days: int = Field(default=60, ge=7, le=365)


class OverspendingRiskRequest(BaseModel):
    days: int = Field(default=30, ge=7, le=365)


class AnomalyAlertUpdateRequest(BaseModel):
    status: str = Field(pattern="^(open|reviewed|dismissed)$")


class ModelStatusItem(BaseModel):
    model_name: str
    version: str
    algorithm: str
    purpose: str
    status: str
    loaded: bool
    artifact_path: str
    training_dataset: str
    input_features: List[str]
    metrics: Dict[str, Any]
    trained_at: Optional[str] = None


class ModelStatusResponse(BaseModel):
    overall_status: str
    models_loaded: int
    total_models: int
    models: List[ModelStatusItem]
    checked_at: datetime
