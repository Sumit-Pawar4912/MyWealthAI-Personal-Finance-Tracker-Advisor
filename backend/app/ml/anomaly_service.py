"""
FinSage AI — Advanced Anomaly Detection Service
Combines trained IsolationForest with per-user category statistics,
frequency spike analysis, and duplicate candidate checks.
Never labels all anomalies as fraud.
"""

from __future__ import annotations

import time
from collections import Counter
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.ml.model_loader import model_manager
from app.ml.preprocessing import fetch_user_transactions, normalize_category
from app.models.analytics import AnomalyAlert


def detect_user_anomalies(
    db: Session,
    user_id: int,
    days: int = 60,
    persist: bool = True,
) -> Dict[str, Any]:
    started_at = time.perf_counter()
    expenses = fetch_user_transactions(db, user_id, days=days, tx_type="expense")
    meta = model_manager.get_metadata("anomaly_detector")
    bundle = model_manager.get_model("anomaly_detector")

    if len(expenses) < 5:
        return {
            "anomalies": [],
            "data_sufficiency": "insufficient_data",
            "model_used": False,
            "model_version": meta.get("version"),
            "message": f"At least 5 expense transactions in the last {days} days are needed to establish a personal baseline.",
        }

    amounts = np.array([float(t.amount) for t in expenses], dtype=float)
    user_median = float(np.median(amounts)) or 1.0
    user_mean = float(np.mean(amounts))
    user_std = float(np.std(amounts))

    # Category medians within user's own history
    cat_amounts: Dict[str, List[float]] = {}
    day_counts = Counter()
    for t in expenses:
        c = normalize_category(t.category)
        cat_amounts.setdefault(c, []).append(float(t.amount))
        day_counts[t.date] += 1

    avg_daily_count = sum(day_counts.values()) / max(len(day_counts), 1)

    # Duplicate candidates: same normalized description + identical amount within 2 days
    seen_txs: Dict[tuple, Any] = {}
    duplicate_ids = set()
    for t in expenses:
        key = ((t.description or "").strip().lower(), round(float(t.amount), 2))
        prev = seen_txs.get(key)
        if prev and abs((t.date - prev.date).days) <= 2:
            duplicate_ids.add(t.id)
        seen_txs[key] = t

    detected: List[Dict[str, Any]] = []
    model_used = bundle is not None

    for t in expenses:
        amt = float(t.amount)
        std_cat = normalize_category(t.category)
        cat_list = cat_amounts.get(std_cat, [user_median])
        cat_med = float(np.median(cat_list)) or user_median

        iso_flag = False
        iso_score = 0.0
        if bundle is not None:
            vec = np.array(
                [[
                    np.log1p(amt),
                    float(t.date.weekday()),
                    1.0 if t.date.weekday() >= 5 else 0.0,
                    float(t.date.day),
                    min(50.0, amt / cat_med),
                ]],
                dtype=float,
            )
            vec_scaled = bundle["scaler"].transform(vec)
            raw_decision = float(bundle["model"].decision_function(vec_scaled)[0])
            iso_flag = int(bundle["model"].predict(vec_scaled)[0]) == -1
            # Convert decision_function (lower = more anomalous) into [0, 1] score
            iso_score = float(np.clip(0.5 - raw_decision, 0.0, 1.0))

        reasons = []
        anomaly_type = None

        z_score = (amt - user_mean) / user_std if user_std > 0 else 0.0
        cat_ratio = amt / cat_med if cat_med > 0 else 1.0

        if t.id in duplicate_ids:
            reasons.append("Potential duplicate charge (matching description and amount within 48 hours)")
            anomaly_type = "duplicate_candidate"
        if z_score >= 2.2 or (iso_flag and amt > user_median * 2.5):
            reasons.append(f"Amount is {cat_ratio:.1f}x your typical {std_cat} median (₹{cat_med:,.2f})")
            anomaly_type = anomaly_type or "amount_outlier"
        elif cat_ratio >= 3.0 and len(cat_list) >= 3:
            reasons.append(f"Unusually high spend for category {std_cat} compared to your historical median")
            anomaly_type = anomaly_type or "category_unusual"
        if day_counts[t.date] >= max(4, avg_daily_count * 2.5) and amt > user_median:
            reasons.append(f"High transaction frequency on {t.date.isoformat()} ({day_counts[t.date]} expenses)")
            anomaly_type = anomaly_type or "frequency_spike"

        if not reasons:
            continue

        combined_score = round(max(iso_score, min(1.0, z_score / 4.0), 0.72 if t.id in duplicate_ids else 0.0), 3)
        if combined_score >= 0.78 or z_score >= 3.0:
            severity = "high"
        elif combined_score >= 0.55 or z_score >= 2.0:
            severity = "medium"
        else:
            severity = "low"

        detected.append({
            "transaction_id": t.id,
            "description": t.description,
            "amount": round(amt, 2),
            "category": t.category,
            "date": t.date.isoformat(),
            "anomaly_type": anomaly_type,
            "severity": severity,
            "anomaly_score": combined_score,
            "explanation": "; ".join(reasons),
        })

    detected.sort(key=lambda x: x["anomaly_score"], reverse=True)

    if persist and detected:
        existing_tx_ids = {
            r[0]
            for r in db.query(AnomalyAlert.transaction_id)
            .filter(AnomalyAlert.user_id == user_id, AnomalyAlert.transaction_id.isnot(None))
            .all()
        }
        for item in detected[:15]:
            if item["transaction_id"] not in existing_tx_ids:
                db.add(
                    AnomalyAlert(
                        user_id=user_id,
                        transaction_id=item["transaction_id"],
                        anomaly_type=item["anomaly_type"],
                        severity=item["severity"],
                        anomaly_score=item["anomaly_score"],
                        explanation=item["explanation"],
                        amount=item["amount"],
                        category=item["category"],
                    )
                )
        db.commit()

    model_manager.log_prediction(
        db=db,
        user_id=user_id,
        model_name="anomaly_detector",
        model_used=model_used,
        prediction_summary={"anomalies_found": len(detected), "days": days},
        started_at=started_at,
    )

    return {
        "anomalies": detected,
        "count": len(detected),
        "based_on_days": days,
        "data_sufficiency": "sufficient",
        "model_used": model_used,
        "model_version": meta.get("version"),
        "note": "Anomalies highlight statistical deviations or duplicate candidates for your review; they are not automatic fraud determinations.",
    }
