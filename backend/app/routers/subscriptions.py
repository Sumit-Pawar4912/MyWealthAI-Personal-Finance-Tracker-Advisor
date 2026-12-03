"""
FinSage AI — Recurring Payments & Subscriptions Router
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.subscription_service import detect_recurring_payments, summarize_subscriptions
from app.models.analytics import RecurringPayment
from app.models.user import User
from app.schemas.features import SubscriptionUpdateRequest

router = APIRouter(prefix="/api/v1/subscriptions", tags=["Subscriptions"])


@router.get("")
def get_subscriptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return summarize_subscriptions(db, current_user.id)


@router.post("/detect")
def run_subscription_detection(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return detect_recurring_payments(db, current_user.id)


@router.patch("/{subscription_id}")
def update_subscription(
    subscription_id: int,
    payload: SubscriptionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(RecurringPayment)
        .filter(RecurringPayment.id == subscription_id, RecurringPayment.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription record not found")

    item.user_confirmed = payload.user_confirmed
    if payload.is_active is not None:
        item.is_active = payload.is_active
    elif payload.user_confirmed is False:
        item.is_active = False
    if payload.category is not None:
        item.category = payload.category.strip()

    db.commit()
    return {"message": "Subscription preference updated", "id": item.id}
