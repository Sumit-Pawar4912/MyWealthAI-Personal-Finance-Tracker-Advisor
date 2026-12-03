"""
FinSage AI — Financial Goal Planner Router
Separates deterministic savings arithmetic from ML-assisted completion projections.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.forecasting_service import forecast_user_spending
from app.models.engagement import Notification
from app.models.goal import FinancialGoal, GoalContribution
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.budget_goal import (
    GoalContributeRequest,
    GoalContributionResponse,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
)

router = APIRouter(prefix="/api/v1/goals", tags=["Financial Goals"])


def _serialize_goal(goal: FinancialGoal, ml_monthly_savings: float | None, ml_status: str) -> dict:
    today = datetime.now(timezone.utc).date()
    target = float(goal.target_amount)
    current = float(goal.current_amount)
    remaining = max(0.0, target - current)
    progress_pct = round(min(100.0, (current / target * 100.0)), 1) if target > 0 else 0.0

    days_left = max(1, (goal.target_date - today).days)
    months_remaining = max(1, math.ceil(days_left / 30.0))
    required_monthly = round(remaining / months_remaining, 2) if remaining > 0 else 0.0

    est_date = None
    if remaining == 0:
        est_date = today
    elif ml_monthly_savings and ml_monthly_savings > 0:
        est_months = math.ceil(remaining / ml_monthly_savings)
        est_date = today + timedelta(days=min(3650, est_months * 30))

    return GoalResponse(
        id=goal.id,
        name=goal.name,
        category=goal.category,
        target_amount=round(target, 2),
        current_amount=round(current, 2),
        remaining_amount=round(remaining, 2),
        progress_pct=progress_pct,
        target_date=goal.target_date,
        months_remaining=months_remaining,
        required_monthly_savings=required_monthly,
        estimated_completion_date=est_date,
        ml_projected_monthly_savings=ml_monthly_savings,
        ml_projection_status=ml_status,
        priority=goal.priority,
        status=goal.status,
        notes=goal.notes,
        contributions=[
            GoalContributionResponse(
                id=c.id,
                amount=float(c.amount),
                note=c.note,
                contributed_at=c.contributed_at,
            )
            for c in sorted(goal.contributions, key=lambda x: x.contributed_at, reverse=True)
        ],
        created_at=goal.created_at,
    ).model_dump(mode="json")


@router.get("")
def list_goals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goals = (
        db.query(FinancialGoal)
        .filter(FinancialGoal.user_id == current_user.id)
        .order_by(FinancialGoal.target_date.asc())
        .all()
    )

    # Estimate ML monthly savings capacity = trailing 60d avg monthly income - ML forecasted monthly expense
    forecast = forecast_user_spending(db, current_user.id, horizon="monthly", periods=1)
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=60)
    incomes = (
        db.query(Transaction)
        .filter(Transaction.user_id == current_user.id, Transaction.type == "income", Transaction.date >= cutoff)
        .all()
    )
    ml_monthly_savings = None
    ml_status = forecast.get("data_sufficiency", "insufficient_data")
    if ml_status == "sufficient" and forecast.get("forecasts") and incomes:
        avg_monthly_income = sum(float(t.amount) for t in incomes) / 2.0
        pred_exp = forecast["forecasts"][0]["predicted"]
        ml_monthly_savings = round(max(0.0, avg_monthly_income - pred_exp), 2)
    elif not incomes:
        ml_status = "insufficient_income_history"

    return {
        "goals": [_serialize_goal(g, ml_monthly_savings, ml_status) for g in goals],
        "ml_monthly_savings_capacity": ml_monthly_savings,
        "ml_projection_status": ml_status,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal_status = "completed" if payload.current_amount >= payload.target_amount else "active"
    goal = FinancialGoal(
        user_id=current_user.id,
        name=payload.name.strip(),
        category=payload.category.strip(),
        target_amount=Decimal(str(round(payload.target_amount, 2))),
        current_amount=Decimal(str(round(payload.current_amount, 2))),
        target_date=payload.target_date,
        priority=payload.priority,
        status=goal_status,
        notes=payload.notes,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return {"message": "Financial goal created successfully", "id": goal.id}


@router.put("/{goal_id}")
def update_goal(
    goal_id: int,
    payload: GoalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = db.query(FinancialGoal).filter(FinancialGoal.id == goal_id, FinancialGoal.user_id == current_user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")

    if payload.name is not None:
        goal.name = payload.name.strip()
    if payload.category is not None:
        goal.category = payload.category.strip()
    if payload.target_amount is not None:
        goal.target_amount = Decimal(str(round(payload.target_amount, 2)))
    if payload.current_amount is not None:
        goal.current_amount = Decimal(str(round(payload.current_amount, 2)))
    if payload.target_date is not None:
        goal.target_date = payload.target_date
    if payload.priority is not None:
        goal.priority = payload.priority
    if payload.status is not None:
        goal.status = payload.status
    if payload.notes is not None:
        goal.notes = payload.notes

    if float(goal.current_amount) >= float(goal.target_amount):
        goal.status = "completed"

    db.commit()
    return {"message": "Goal updated successfully", "id": goal.id}


@router.post("/{goal_id}/contribute")
def contribute_to_goal(
    goal_id: int,
    payload: GoalContributeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = db.query(FinancialGoal).filter(FinancialGoal.id == goal_id, FinancialGoal.user_id == current_user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")

    contrib = GoalContribution(
        goal_id=goal.id,
        user_id=current_user.id,
        amount=Decimal(str(round(payload.amount, 2))),
        note=payload.note,
    )
    goal.current_amount = Decimal(str(round(float(goal.current_amount) + payload.amount, 2)))
    if float(goal.current_amount) >= float(goal.target_amount):
        goal.status = "completed"
        db.add(
            Notification(
                user_id=current_user.id,
                title=f"Goal Achieved: {goal.name}",
                message=f"Congratulations! You reached your target of ₹{float(goal.target_amount):,.2f} for {goal.name}.",
                notification_type="goal",
                severity="success",
                action_url="/goals",
            )
        )

    db.add(contrib)
    db.commit()
    return {"message": "Contribution recorded successfully", "current_amount": float(goal.current_amount), "status": goal.status}


@router.delete("/{goal_id}")
def delete_goal(
    goal_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = db.query(FinancialGoal).filter(FinancialGoal.id == goal_id, FinancialGoal.user_id == current_user.id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found")
    db.delete(goal)
    db.commit()
    return {"message": "Goal deleted successfully"}
