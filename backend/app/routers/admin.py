"""
FinSage AI — Admin Management Router
"""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.connection import get_db
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.features import AdminResetPasswordRequest

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])


@router.get("/users")
def list_users(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=200),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User).order_by(User.id.asc())
    total = query.count()
    pages = max(1, math.ceil(total / per_page)) if total > 0 else 0
    users = query.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "users": [u.to_dict() for u in users],
        "total": total,
        "pages": pages,
        "current_page": page,
    }


@router.get("/users/{user_id}")
def get_user_details(
    user_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    tx_count = db.query(Transaction).filter(Transaction.user_id == user_id).count()
    expenses = (
        db.query(func.sum(Transaction.amount))
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .scalar()
        or 0
    )
    income = (
        db.query(func.sum(Transaction.amount))
        .filter(Transaction.user_id == user_id, Transaction.type == "income")
        .scalar()
        or 0
    )

    return {
        "user": user.to_dict(),
        "transaction_count": tx_count,
        "total_expense": round(float(expenses), 2),
        "total_income": round(float(income), 2),
        "balance": round(float(income) - float(expenses), 2),
    }


@router.post("/users/{user_id}/reset-password")
def reset_user_password(
    user_id: int,
    payload: AdminResetPasswordRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.set_password(payload.password)
    db.commit()
    return {"message": f"Password reset for {user.email}", "user": user.to_dict()}


@router.post("/users/{user_id}/toggle-admin")
def toggle_admin(
    user_id: int,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot revoke your own admin status")

    user.is_admin = not user.is_admin
    db.commit()
    db.refresh(user)
    return {"message": f"Admin status set to {user.is_admin} for {user.email}", "user": user.to_dict()}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Use account settings to delete your own account")

    email = user.email
    db.delete(user)
    db.commit()
    return {"message": f"User {email} deleted successfully"}


@router.get("/stats")
def admin_stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    admin_count = db.query(User).filter(User.is_admin.is_(True)).count()
    total_transactions = db.query(Transaction).count()
    total_expenses = db.query(func.sum(Transaction.amount)).filter(Transaction.type == "expense").scalar() or 0
    total_income = db.query(func.sum(Transaction.amount)).filter(Transaction.type == "income").scalar() or 0

    return {
        "total_users": total_users,
        "admin_count": admin_count,
        "total_transactions": total_transactions,
        "total_expenses": round(float(total_expenses), 2),
        "total_income": round(float(total_income), 2),
        "system_balance": round(float(total_income) - float(total_expenses), 2),
    }
