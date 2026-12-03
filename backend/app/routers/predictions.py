"""
FinSage AI — ML Inference, Categorization, Forecasting, Anomaly Detection & Model Status Router
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.anomaly_service import detect_user_anomalies
from app.ml.categorization_service import categorize_description, save_category_feedback
from app.ml.forecasting_service import forecast_user_spending
from app.ml.model_loader import model_manager
from app.ml.prediction_service import predict_overspending_risk
from app.models.analytics import AnomalyAlert
from app.models.user import User
from app.schemas.ml import (
    AnomalyAlertUpdateRequest,
    AnomalyDetectionRequest,
    CategorizeFeedbackRequest,
    CategorizeRequest,
    ForecastRequest,
    OverspendingRiskRequest,
)

router = APIRouter(prefix="/api/v1/ml", tags=["Machine Learning"])


@router.post("/categorize")
def categorize_transaction(
    payload: CategorizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return categorize_description(
        description=payload.description,
        amount=payload.amount,
        merchant=payload.merchant,
        db=db,
        user_id=current_user.id,
    )


@router.post("/categorize/feedback")
def submit_categorization_feedback(
    payload: CategorizeFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fb = save_category_feedback(
        db=db,
        user_id=current_user.id,
        description=payload.description,
        corrected_category=payload.corrected_category,
        predicted_category=payload.predicted_category,
        transaction_id=payload.transaction_id,
    )
    return {"message": "Category correction saved for future model improvement", "feedback_id": fb.id}


@router.post("/forecast")
def run_spending_forecast(
    payload: ForecastRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return forecast_user_spending(
        db=db,
        user_id=current_user.id,
        horizon=payload.horizon,
        periods=payload.periods,
        category=payload.category,
    )


@router.post("/anomaly-detection")
def run_anomaly_detection(
    payload: AnomalyDetectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return detect_user_anomalies(db=db, user_id=current_user.id, days=payload.days, persist=True)


@router.get("/anomalies")
def get_anomaly_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alerts = (
        db.query(AnomalyAlert)
        .filter(AnomalyAlert.user_id == current_user.id)
        .order_by(AnomalyAlert.detected_at.desc())
        .limit(50)
        .all()
    )
    return {
        "alerts": [
            {
                "id": a.id,
                "transaction_id": a.transaction_id,
                "anomaly_type": a.anomaly_type,
                "severity": a.severity,
                "anomaly_score": a.anomaly_score,
                "explanation": a.explanation,
                "amount": float(a.amount) if a.amount is not None else None,
                "category": a.category,
                "status": a.status,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in alerts
        ]
    }


@router.patch("/anomalies/{alert_id}")
def update_anomaly_status(
    alert_id: int,
    payload: AnomalyAlertUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alert = (
        db.query(AnomalyAlert)
        .filter(AnomalyAlert.id == alert_id, AnomalyAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly alert not found")
    alert.status = payload.status
    db.commit()
    return {"message": "Anomaly alert updated", "status": alert.status}


@router.post("/overspending-risk")
def run_overspending_risk(
    payload: OverspendingRiskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return predict_overspending_risk(db=db, user_id=current_user.id, days=payload.days)


@router.get("/model-status")
def get_model_status(_: User = Depends(get_current_user)):
    return model_manager.get_status_report()
