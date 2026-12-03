"""
FinSage AI — AI Financial Health Score Service
Uses trained GradientBoostingRegressor (financial_health.joblib) with
perturbation-based explainable factor attribution and historical tracking.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

from app.ml.model_loader import model_manager
from app.ml.preprocessing import build_health_score_features
from app.models.analytics import FinancialHealthHistory


def _grade_for_score(score: float) -> str:
    if score >= 80:
        return "Excellent"
    if score >= 65:
        return "Good"
    if score >= 50:
        return "Fair"
    return "Needs Attention"


def compute_financial_health(
    db: Session,
    user_id: int,
    target_month: Optional[str] = None,
    persist: bool = True,
) -> Dict[str, Any]:
    started_at = time.perf_counter()
    features, context, sufficiency = build_health_score_features(db, user_id, target_month=target_month)
    meta = model_manager.get_metadata("financial_health")
    bundle = model_manager.get_model("financial_health")

    if sufficiency == "insufficient_data":
        return {
            "score": None,
            "grade": "Unavailable",
            "period_month": context.get("period_month"),
            "data_sufficiency": "insufficient_data",
            "model_used": False,
            "model_version": meta.get("version"),
            "factors": [],
            "recommendations": [
                {
                    "title": "Add More Transaction History",
                    "description": "Record at least 3 transactions (including income and expenses) so FinSage AI can compute a reliable ML Financial Health Score.",
                    "priority": "medium",
                }
            ],
            "previous_month_comparison": None,
            "message": "Insufficient transaction history to compute a reliable ML financial health score.",
        }

    if bundle is None:
        return {
            "score": None,
            "grade": "Unavailable",
            "period_month": context.get("period_month"),
            "data_sufficiency": sufficiency,
            "model_used": False,
            "model_version": meta.get("version"),
            "factors": [],
            "recommendations": [],
            "previous_month_comparison": None,
            "message": "Financial health ML model artifact is not loaded.",
        }

    model = bundle["model"]
    feature_names: List[str] = bundle["feature_names"]
    baselines: Dict[str, float] = bundle.get("feature_baselines", {})

    x_vec = np.array([[features[col] for col in feature_names]], dtype=float)
    score = float(np.clip(model.predict(x_vec)[0], 0.0, 100.0))
    score = round(score, 1)
    grade = _grade_for_score(score)

    # Local perturbation explainability relative to model baseline
    human_labels = {
        "savings_rate": "Savings Rate",
        "expense_ratio": "Expense-to-Income Ratio",
        "budget_utilization": "Budget Adherence",
        "recurring_ratio": "Recurring Obligations Share",
        "volatility_cv": "Spending Consistency",
        "discretionary_share": "Discretionary Spending Share",
    }
    factors = []
    for idx, col in enumerate(feature_names):
        baseline_vec = x_vec.copy()
        baseline_vec[0, idx] = baselines.get(col, x_vec[0, idx])
        baseline_score = float(np.clip(model.predict(baseline_vec)[0], 0.0, 100.0))
        impact = round(score - baseline_score, 2)
        factors.append({
            "feature": col,
            "label": human_labels.get(col, col),
            "value": round(features[col], 3),
            "impact_points": impact,
            "direction": "positive" if impact >= 0 else "negative",
            "importance": bundle.get("feature_importances", {}).get(col, 0.0),
        })
    factors.sort(key=lambda f: abs(f["impact_points"]), reverse=True)

    # Educational recommendations grounded in observed metrics
    recommendations = []
    if features["savings_rate"] < 0.2:
        recommendations.append({
            "title": "Strengthen Monthly Savings Buffer",
            "description": f"Your current savings rate is {features['savings_rate'] * 100:.1f}%. Gradually targeting 20% creates stronger resilience against unexpected expenses.",
            "priority": "high",
        })
    if features["expense_ratio"] > 0.85:
        recommendations.append({
            "title": "High Expense-to-Income Ratio",
            "description": f"Expenses represent {features['expense_ratio'] * 100:.1f}% of your income baseline. Reviewing top discretionary categories can free cash flow.",
            "priority": "high",
        })
    if not context.get("has_budgets"):
        recommendations.append({
            "title": "Set Category Budgets",
            "description": "You have no active budgets configured. Adding category caps in Smart Budgets improves tracking and adherence.",
            "priority": "medium",
        })
    elif features["budget_utilization"] > 1.0:
        recommendations.append({
            "title": "Budget Limits Exceeded",
            "description": "Your average budget utilization has crossed 100%. Adjust limits or curb non-essential spend for the rest of the cycle.",
            "priority": "high",
        })
    if features["volatility_cv"] > 0.7:
        recommendations.append({
            "title": "Stabilize Weekly Spending",
            "description": "Weekly spending swings significantly from week to week. Smoothing large discretionary purchases improves predictability.",
            "priority": "medium",
        })
    if not recommendations:
        recommendations.append({
            "title": "Healthy Financial Trajectory",
            "description": f"Your savings rate ({features['savings_rate'] * 100:.1f}%) and spending consistency support strong long-term financial wellness.",
            "priority": "low",
        })

    # Previous month comparison from persisted history
    period_month = context["period_month"]
    prev_record = (
        db.query(FinancialHealthHistory)
        .filter(
            FinancialHealthHistory.user_id == user_id,
            FinancialHealthHistory.period_month < period_month,
        )
        .order_by(FinancialHealthHistory.period_month.desc())
        .first()
    )
    prev_comparison = None
    if prev_record:
        diff = round(score - prev_record.score, 1)
        prev_comparison = {
            "previous_month": prev_record.period_month,
            "previous_score": prev_record.score,
            "delta": diff,
            "trend": "improved" if diff > 0 else ("declined" if diff < 0 else "unchanged"),
        }

    if persist:
        existing = (
            db.query(FinancialHealthHistory)
            .filter(
                FinancialHealthHistory.user_id == user_id,
                FinancialHealthHistory.period_month == period_month,
            )
            .first()
        )
        if existing:
            existing.score = score
            existing.grade = grade
            existing.model_version = meta.get("version", "2.0.0")
            existing.data_sufficiency = sufficiency
            existing.factors_json = {"factors": factors, "features": features}
            existing.recommendations_json = recommendations
        else:
            db.add(
                FinancialHealthHistory(
                    user_id=user_id,
                    period_month=period_month,
                    score=score,
                    grade=grade,
                    model_version=meta.get("version", "2.0.0"),
                    data_sufficiency=sufficiency,
                    factors_json={"factors": factors, "features": features},
                    recommendations_json=recommendations,
                )
            )
        db.commit()

    model_manager.log_prediction(
        db=db,
        user_id=user_id,
        model_name="financial_health",
        model_used=True,
        prediction_summary={"score": score, "grade": grade, "sufficiency": sufficiency},
        started_at=started_at,
    )

    return {
        "score": score,
        "grade": grade,
        "period_month": period_month,
        "data_sufficiency": sufficiency,
        "model_used": True,
        "model_version": meta.get("version"),
        "context": context,
        "factors": factors,
        "recommendations": recommendations,
        "previous_month_comparison": prev_comparison,
    }
