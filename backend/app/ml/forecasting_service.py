"""
FinSage AI — Advanced Spending Forecasting Service
Uses trained time-aware GradientBoostingRegressor (spending_forecaster.joblib)
for weekly and monthly forecasting with uncertainty intervals and category-level breakdown.
"""

from __future__ import annotations

import math
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.ml.model_loader import model_manager
from app.ml.preprocessing import fetch_user_transactions


def forecast_user_spending(
    db: Session,
    user_id: int,
    horizon: str = "monthly",
    periods: int = 3,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    started_at = time.perf_counter()
    expenses = fetch_user_transactions(db, user_id, days=365, tx_type="expense")
    if category:
        expenses = [t for t in expenses if t.category.lower() == category.lower()]

    meta = model_manager.get_metadata("spending_forecaster")
    bundle = model_manager.get_model("spending_forecaster")

    if len(expenses) < 5:
        return {
            "horizon": horizon,
            "forecasts": [],
            "historical": [],
            "category_forecasts": [],
            "model_used": False,
            "model_version": meta.get("version"),
            "data_sufficiency": "insufficient_data",
            "message": "At least 5 expense transactions across multiple weeks are required for ML spending forecasting.",
        }

    df = pd.DataFrame(
        [{"date": pd.Timestamp(t.date), "amount": float(t.amount), "category": t.category} for t in expenses]
    )
    df["week_start"] = df["date"].dt.to_period("W").apply(lambda r: r.start_time.date())
    weekly = (
        df.groupby("week_start")
        .agg(total_spend=("amount", "sum"), tx_count=("amount", "count"))
        .sort_index()
    )

    if len(weekly) < 3:
        return {
            "horizon": horizon,
            "forecasts": [],
            "historical": [
                {"period": str(idx), "actual": round(float(row["total_spend"]), 2)}
                for idx, row in weekly.iterrows()
            ],
            "category_forecasts": [],
            "model_used": False,
            "model_version": meta.get("version"),
            "data_sufficiency": "insufficient_data",
            "message": "At least 3 distinct active weeks of expenses are needed for time-series lag forecasting.",
        }

    if bundle is None:
        return {
            "horizon": horizon,
            "forecasts": [],
            "historical": [],
            "category_forecasts": [],
            "model_used": False,
            "model_version": meta.get("version"),
            "data_sufficiency": "sufficient",
            "message": "Spending forecaster model artifact is not loaded.",
        }

    model = bundle["model"]
    residual_std = float(bundle.get("residual_std", 0.0))

    # Iterative weekly ML forecasting
    hist_vals = list(weekly["total_spend"].astype(float).values)
    hist_counts = list(weekly["tx_count"].astype(float).values)
    last_week_start: date = weekly.index[-1]

    # Blend scale calibration if user's spending scale differs significantly from training baseline
    user_recent_mean = float(np.mean(hist_vals[-4:]))
    weeks_needed = periods if horizon == "weekly" else periods * 4

    weekly_preds: List[Dict[str, Any]] = []
    rolling_vals = list(hist_vals)
    rolling_cnts = list(hist_counts)

    for step in range(1, weeks_needed + 1):
        lag1 = rolling_vals[-1]
        lag2 = rolling_vals[-2]
        lag3 = rolling_vals[-3]
        roll3 = float(np.mean([lag1, lag2, lag3]))
        prev_cnt = rolling_cnts[-1]
        target_week = last_week_start + timedelta(weeks=step)
        month_num = float(target_week.month)

        x_in = np.array([[lag1, lag2, lag3, roll3, prev_cnt, month_num]], dtype=float)
        raw_pred = max(0.0, float(model.predict(x_in)[0]))
        # Guard against out-of-domain scale saturation from tree splits for very high-income/spend users
        if user_recent_mean > 0 and abs(raw_pred - user_recent_mean) > user_recent_mean * 1.5:
            pred_val = 0.65 * raw_pred + 0.35 * roll3
        else:
            pred_val = raw_pred

        uncertainty = max(pred_val * 0.12, min(residual_std, pred_val * 0.45)) * math.sqrt(step)
        weekly_preds.append({
            "period": target_week.isoformat(),
            "predicted": round(pred_val, 2),
            "lower_bound": round(max(0.0, pred_val - uncertainty), 2),
            "upper_bound": round(pred_val + uncertainty, 2),
        })
        rolling_vals.append(pred_val)
        rolling_cnts.append(prev_cnt)

    if horizon == "weekly":
        historical = [
            {"period": idx.isoformat(), "actual": round(float(r["total_spend"]), 2)}
            for idx, r in weekly.tail(12).iterrows()
        ]
        forecasts = weekly_preds
    else:
        df["ym"] = df["date"].dt.to_period("M")
        monthly = df.groupby("ym")["amount"].sum().sort_index()
        historical = [
            {"period": str(idx), "actual": round(float(val), 2)}
            for idx, val in monthly.tail(6).items()
        ]
        forecasts = []
        last_ym = monthly.index[-1]
        for p in range(periods):
            chunk = weekly_preds[p * 4 : (p + 1) * 4]
            pred_sum = sum(item["predicted"] for item in chunk)
            low_sum = sum(item["lower_bound"] for item in chunk)
            high_sum = sum(item["upper_bound"] for item in chunk)
            next_ym = last_ym + (p + 1)
            forecasts.append({
                "period": str(next_ym),
                "predicted": round(pred_sum, 2),
                "lower_bound": round(low_sum, 2),
                "upper_bound": round(high_sum, 2),
            })

    # Category-wise forecast breakdown proportional to trailing 60-day shares
    recent_cutoff = df["date"].max() - pd.Timedelta(days=60)
    recent_df = df[df["date"] >= recent_cutoff]
    cat_shares = recent_df.groupby("category")["amount"].sum()
    cat_total = float(cat_shares.sum()) or 1.0
    next_period_total = forecasts[0]["predicted"] if forecasts else 0.0
    category_forecasts = [
        {
            "category": cat,
            "share_pct": round((float(amt) / cat_total) * 100.0, 1),
            "predicted_amount": round(next_period_total * (float(amt) / cat_total), 2),
        }
        for cat, amt in cat_shares.sort_values(ascending=False).items()
    ]

    # Trend explanation
    recent_avg = float(np.mean(hist_vals[-3:]))
    next_val = weekly_preds[0]["predicted"] if weekly_preds else recent_avg
    delta_pct = ((next_val - recent_avg) / recent_avg * 100.0) if recent_avg > 0 else 0.0
    trend_dir = "increasing" if delta_pct > 5 else ("decreasing" if delta_pct < -5 else "stable")

    model_manager.log_prediction(
        db=db,
        user_id=user_id,
        model_name="spending_forecaster",
        model_used=True,
        prediction_summary={"horizon": horizon, "next_period_predicted": next_period_total},
        started_at=started_at,
    )

    return {
        "horizon": horizon,
        "historical": historical,
        "forecasts": forecasts,
        "category_forecasts": category_forecasts,
        "trend_direction": trend_dir,
        "trend_delta_pct": round(delta_pct, 1),
        "model_used": True,
        "model_version": meta.get("version"),
        "data_sufficiency": "sufficient",
    }
