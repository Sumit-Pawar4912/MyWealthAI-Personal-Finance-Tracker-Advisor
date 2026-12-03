"""
FinSage AI — Smart Budget Planner Router
Combines deterministic actual spending arithmetic with ML spending forecasts and overspending risk.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.forecasting_service import forecast_user_spending
from app.ml.prediction_service import predict_overspending_risk
from app.ml.preprocessing import normalize_category
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget_goal import BudgetCreate, BudgetStatusItem, BudgetUpdate

router = APIRouter(prefix="/api/v1/budgets", tags=["Smart Budgets"])


def _period_window(period_type: str) -> tuple[date, date]:
    today = datetime.now(timezone.utc).date()
    if period_type == "weekly":
        start_d = today - timedelta(days=today.weekday())
        end_d = start_d + timedelta(days=7)
        return start_d, end_d
    start_d = date(today.year, today.month, 1)
    end_d = date(today.year + 1, 1, 1) if today.month == 12 else date(today.year, today.month + 1, 1)
    return start_d, end_d


@router.get("")
def list_budgets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    budgets = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id)
        .order_by(Budget.created_at.desc())
        .all()
    )

    risk = predict_overspending_risk(db, current_user.id, days=30)
    monthly_forecast = forecast_user_spending(db, current_user.id, horizon="monthly", periods=1)
    weekly_forecast = forecast_user_spending(db, current_user.id, horizon="weekly", periods=1)

    cat_forecast_map = {
        normalize_category(item["category"]).lower(): item["predicted_amount"]
        for item in monthly_forecast.get("category_forecasts", [])
    }

    items = []
    for b in budgets:
        start_d, end_d = _period_window(b.period_type)
        txs = (
            db.query(Transaction)
            .filter(
                Transaction.user_id == current_user.id,
                Transaction.type == "expense",
                Transaction.date >= start_d,
                Transaction.date < end_d,
            )
            .all()
        )
        if b.category.lower() == "all":
            actual_spent = sum(float(t.amount) for t in txs)
            predicted = (
                monthly_forecast["forecasts"][0]["predicted"]
                if b.period_type == "monthly" and monthly_forecast.get("forecasts")
                else (weekly_forecast["forecasts"][0]["predicted"] if b.period_type == "weekly" and weekly_forecast.get("forecasts") else None)
            )
            sufficiency = monthly_forecast.get("data_sufficiency", "insufficient_data")
        else:
            norm_b = normalize_category(b.category).lower()
            actual_spent = sum(
                float(t.amount)
                for t in txs
                if normalize_category(t.category).lower() == norm_b or t.category.lower() == b.category.lower()
            )
            predicted = cat_forecast_map.get(norm_b) if b.period_type == "monthly" else None
            sufficiency = monthly_forecast.get("data_sufficiency", "insufficient_data")

        limit_val = float(b.amount_limit)
        util_pct = round((actual_spent / limit_val * 100.0), 1) if limit_val > 0 else 0.0
        items.append(
            BudgetStatusItem(
                id=b.id,
                name=b.name,
                category=b.category,
                period_type=b.period_type,
                amount_limit=round(limit_val, 2),
                actual_spent=round(actual_spent, 2),
                remaining=round(limit_val - actual_spent, 2),
                utilization_pct=util_pct,
                alert_threshold_pct=b.alert_threshold_pct,
                is_active=b.is_active,
                is_over_budget=actual_spent > limit_val,
                is_near_limit=util_pct >= b.alert_threshold_pct,
                predicted_period_spend=predicted,
                overspending_risk_label=risk.get("risk_label"),
                ml_data_sufficiency=sufficiency,
                created_at=b.created_at,
            ).model_dump(mode="json")
        )

    return {
        "budgets": items,
        "overspending_risk": risk,
        "total_planned": round(sum(i["amount_limit"] for i in items if i["is_active"]), 2),
        "total_actual_spent": round(sum(i["actual_spent"] for i in items if i["is_active"]), 2),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    budget = Budget(
        user_id=current_user.id,
        name=payload.name.strip(),
        category=payload.category.strip(),
        period_type=payload.period_type,
        amount_limit=Decimal(str(round(payload.amount_limit, 2))),
        alert_threshold_pct=payload.alert_threshold_pct,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return {"message": "Budget created successfully", "id": budget.id}


@router.put("/{budget_id}")
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    budget = db.query(Budget).filter(Budget.id == budget_id, Budget.user_id == current_user.id).first()
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")

    if payload.name is not None:
        budget.name = payload.name.strip()
    if payload.category is not None:
        budget.category = payload.category.strip()
    if payload.period_type is not None:
        budget.period_type = payload.period_type
    if payload.amount_limit is not None:
        budget.amount_limit = Decimal(str(round(payload.amount_limit, 2)))
    if payload.alert_threshold_pct is not None:
        budget.alert_threshold_pct = payload.alert_threshold_pct
    if payload.is_active is not None:
        budget.is_active = payload.is_active

    db.commit()
    return {"message": "Budget updated successfully", "id": budget.id}


@router.delete("/{budget_id}")
def delete_budget(
    budget_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    budget = db.query(Budget).filter(Budget.id == budget_id, Budget.user_id == current_user.id).first()
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    db.delete(budget)
    db.commit()
    return {"message": "Budget deleted successfully"}
