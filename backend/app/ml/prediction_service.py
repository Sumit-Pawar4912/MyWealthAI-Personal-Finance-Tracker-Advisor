"""
FinSage AI — Overspending Risk Prediction Service
Reuses the existing trained RandomForestClassifier (overspending_risk_model.pkl)
via centralized MLModelManager. Never substitutes hardcoded formulas for ML predictions.
"""

from __future__ import annotations

import time
from typing import Any, Dict

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.model_loader import model_manager
from app.ml.preprocessing import build_overspending_features, fetch_user_transactions


RISK_LABELS = {0: "low", 1: "medium", 2: "high"}


def predict_overspending_risk(
    db: Session,
    user_id: int,
    days: int = 30,
) -> Dict[str, Any]:
    started_at = time.perf_counter()
    transactions = fetch_user_transactions(db, user_id, days=days)
    features, has_enough = build_overspending_features(transactions)

    model = model_manager.get_model("overspending_risk")
    meta = model_manager.get_metadata("overspending_risk")

    if not has_enough:
        return {
            "risk_score": None,
            "risk_label": "unknown",
            "predicted_class": None,
            "based_on_days": days,
            "features_used": list(features.keys()),
            "feature_values": features,
            "model_used": False,
            "model_version": meta.get("version"),
            "data_sufficiency": "insufficient_data",
            "message": f"At least 2 transactions within the last {days} days are required for overspending risk inference.",
        }

    if model is None:
        return {
            "risk_score": None,
            "risk_label": "unavailable",
            "predicted_class": None,
            "based_on_days": days,
            "features_used": list(features.keys()),
            "feature_values": features,
            "model_used": False,
            "model_version": meta.get("version"),
            "data_sufficiency": "sufficient",
            "message": "Overspending risk model artifact is not loaded.",
        }

    feature_order = meta.get("input_features") or list(features.keys())
    input_df = pd.DataFrame([{k: features.get(k, 0.0) for k in feature_order}])[feature_order]

    pred_class = int(model.predict(input_df)[0])
    risk_label = RISK_LABELS.get(pred_class, "medium")

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(input_df)[0]
        classes = list(getattr(model, "classes_", [0, 1, 2]))
        class_probs = {int(c): float(p) for c, p in zip(classes, probs)}
        # Expected risk normalized to [0, 1] across classes 0 (0.0), 1 (0.5), 2 (1.0)
        risk_score = round(
            0.0 * class_probs.get(0, 0.0)
            + 0.5 * class_probs.get(1, 0.0)
            + 1.0 * class_probs.get(2, 0.0),
            3,
        )
        probabilities = {RISK_LABELS.get(k, str(k)): round(v, 3) for k, v in class_probs.items()}
    else:
        risk_score = round(pred_class / 2.0, 3)
        probabilities = {}

    model_manager.log_prediction(
        db=db,
        user_id=user_id,
        model_name="overspending_risk",
        model_used=True,
        prediction_summary={"risk_label": risk_label, "risk_score": risk_score},
        started_at=started_at,
    )

    return {
        "risk_score": risk_score,
        "risk_label": risk_label,
        "predicted_class": pred_class,
        "probabilities": probabilities,
        "based_on_days": days,
        "features_used": feature_order,
        "feature_values": features,
        "model_used": True,
        "model_version": meta.get("version"),
        "data_sufficiency": "sufficient",
    }
