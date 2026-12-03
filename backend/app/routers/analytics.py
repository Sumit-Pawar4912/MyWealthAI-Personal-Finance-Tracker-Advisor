"""
FinSage AI — Analytics Router
Provides deterministic spending trends & category breakdowns alongside ML predictions.
"""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.anomaly_service import detect_user_anomalies
from app.ml.forecasting_service import forecast_user_spending
from app.ml.health_score_service import compute_financial_health
from app.ml.prediction_service import predict_overspending_risk
from app.ml.preprocessing import fetch_user_transactions
from app.models.user import User

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/spending-trends")
def spending_trends(
    days: int = Query(default=30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    txs = fetch_user_transactions(db, current_user.id, days=days, tx_type="expense")
    if not txs:
        return {
            "total_spent": 0.0,
            "daily_average": 0.0,
            "highest_spending_day": None,
            "lowest_spending_day": None,
            "trend": "insufficient_data",
            "transaction_count": 0,
        }

    df = pd.DataFrame([{"date": t.date, "amount": float(t.amount)} for t in txs])
    daily = df.groupby("date")["amount"].sum().sort_index()
    total_spent = float(df["amount"].sum())
    daily_avg = float(daily.mean())

    if len(daily) > 1:
        mid = len(daily) // 2
        first_avg = float(daily.iloc[:mid].mean())
        second_avg = float(daily.iloc[mid:].mean())
        trend = "increasing" if second_avg > first_avg else "decreasing"
    else:
        trend = "stable"

    return {
        "total_spent": round(total_spent, 2),
        "daily_average": round(daily_avg, 2),
        "highest_spending_day": round(float(daily.max()), 2),
        "lowest_spending_day": round(float(daily.min()), 2),
        "trend": trend,
        "transaction_count": len(txs),
    }


@router.get("/spending-by-category")
def spending_by_category(
    days: int = Query(default=30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    txs = fetch_user_transactions(db, current_user.id, days=days, tx_type="expense")
    if not txs:
        return {"categories": {}, "total": 0.0}

    totals: dict[str, float] = {}
    for t in txs:
        cat = t.category or "Other"
        totals[cat] = totals.get(cat, 0.0) + float(t.amount)

    grand_total = sum(totals.values())
    breakdown = {
        cat: {
            "amount": round(amt, 2),
            "percentage": round((amt / grand_total) * 100.0, 1) if grand_total > 0 else 0.0,
        }
        for cat, amt in sorted(totals.items(), key=lambda x: x[1], reverse=True)
    }
    return {"categories": breakdown, "total": round(grand_total, 2)}


@router.get("/spending-prediction")
def spending_prediction(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = forecast_user_spending(db, current_user.id, horizon="monthly", periods=1)
    if res.get("forecasts"):
        return {
            "predicted_spending": res["forecasts"][0]["predicted"],
            "lower_bound": res["forecasts"][0]["lower_bound"],
            "upper_bound": res["forecasts"][0]["upper_bound"],
            "confidence": "high" if res["data_sufficiency"] == "sufficient" else "low",
            "model_used": res["model_used"],
            "model_version": res["model_version"],
        }
    return {
        "predicted_spending": None,
        "confidence": "insufficient_data",
        "model_used": False,
        "message": res.get("message", "Insufficient history for prediction"),
    }


@router.get("/anomalies")
def get_anomalies(
    days: int = Query(default=60, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return detect_user_anomalies(db, current_user.id, days=days, persist=True)


@router.get("/overspending-risk")
def get_overspending_risk(
    days: int = Query(default=30, ge=7, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return predict_overspending_risk(db, current_user.id, days=days)


@router.get("/recommendations")
def get_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    health = compute_financial_health(db, current_user.id, persist=False)
    return {
        "recommendations": health.get("recommendations", []),
        "health_score": health.get("score"),
        "data_sufficiency": health.get("data_sufficiency"),
    }
