"""
FinSage AI — Automatic Expense Categorization Service
Uses trained TF-IDF + LogisticRegression classifier and records user corrections.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.ml.model_loader import model_manager
from app.models.analytics import CategorizationFeedback
from app.models.transaction import Transaction


def categorize_description(
    description: str,
    amount: Optional[float] = None,
    merchant: Optional[str] = None,
    db: Optional[Session] = None,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    started_at = time.perf_counter()
    text = f"{merchant or ''} {description or ''}".strip()
    model = model_manager.get_model("expense_categorizer")
    meta = model_manager.get_metadata("expense_categorizer")

    if not text:
        return {
            "predicted_category": "Other",
            "confidence": 0.0,
            "alternatives": [],
            "model_used": False,
            "model_version": meta.get("version"),
            "message": "Empty description provided.",
        }

    if model is None:
        return {
            "predicted_category": "Other",
            "confidence": 0.0,
            "alternatives": [],
            "model_used": False,
            "model_version": meta.get("version"),
            "message": "Expense categorizer model is not loaded.",
        }

    pred_cat = str(model.predict([text])[0])
    alternatives = []
    confidence = 0.0

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba([text])[0]
        classes = [str(c) for c in model.classes_]
        ranked = sorted(zip(classes, probs), key=lambda x: x[1], reverse=True)
        confidence = round(float(ranked[0][1]), 4)
        alternatives = [{"category": c, "confidence": round(float(p), 4)} for c, p in ranked[:3]]

    if db is not None:
        model_manager.log_prediction(
            db=db,
            user_id=user_id,
            model_name="expense_categorizer",
            model_used=True,
            prediction_summary={"predicted_category": pred_cat, "confidence": confidence},
            started_at=started_at,
        )

    return {
        "predicted_category": pred_cat,
        "confidence": confidence,
        "alternatives": alternatives,
        "model_used": True,
        "model_version": meta.get("version"),
    }


def save_category_feedback(
    db: Session,
    user_id: int,
    description: str,
    corrected_category: str,
    predicted_category: Optional[str] = None,
    transaction_id: Optional[int] = None,
) -> CategorizationFeedback:
    if transaction_id is not None:
        tx = (
            db.query(Transaction)
            .filter(Transaction.id == transaction_id, Transaction.user_id == user_id)
            .first()
        )
        if tx:
            tx.category = corrected_category

    fb = CategorizationFeedback(
        user_id=user_id,
        transaction_id=transaction_id,
        description=description.strip(),
        predicted_category=predicted_category,
        corrected_category=corrected_category.strip(),
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb
