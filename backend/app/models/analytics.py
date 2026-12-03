"""
FinSage AI — ML Metadata, Prediction Logs, Health History, Anomalies, Recurring Payments, Feedback
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class FinancialHealthHistory(Base):
    """Historical ML-computed financial health scores."""

    __tablename__ = "financial_health_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    period_month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    score: Mapped[float] = mapped_column(Float, nullable=False)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    data_sufficiency: Mapped[str] = mapped_column(String(30), nullable=False, default="sufficient")
    factors_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    recommendations_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="health_history")


class MLModelMetadata(Base):
    """Registry metadata for trained ML models."""

    __tablename__ = "ml_model_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(120), nullable=False)
    purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    training_dataset: Mapped[str] = mapped_column(String(255), nullable=False)
    input_features_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ready")
    trained_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class MLPredictionLog(Base):
    """Audit log of ML inference calls (without exposing raw private transaction payloads)."""

    __tablename__ = "ml_prediction_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    model_used: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    prediction_summary: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)


class AnomalyAlert(Base):
    """Persisted anomaly detection alerts per user."""

    __tablename__ = "anomaly_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True)
    anomaly_type: Mapped[str] = mapped_column(String(50), nullable=False)  # amount_outlier, category_unusual, frequency_spike, duplicate_candidate
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low, medium, high
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")  # open, reviewed, dismissed
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="anomaly_alerts")


class RecurringPayment(Base):
    """Detected or user-verified recurring payments and subscriptions."""

    __tablename__ = "recurring_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    cadence: Mapped[str] = mapped_column(String(30), nullable=False)  # weekly, monthly, quarterly, annual
    average_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    last_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_change_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_paid_date: Mapped[date] = mapped_column(Date, nullable=False)
    next_expected_date: Mapped[date] = mapped_column(Date, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    user_confirmed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)  # True=confirmed, False=rejected, None=auto-detected
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="recurring_payments")


class CategorizationFeedback(Base):
    """Stores manual user category corrections for future model retraining."""

    __tablename__ = "categorization_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    predicted_category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    corrected_category: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
