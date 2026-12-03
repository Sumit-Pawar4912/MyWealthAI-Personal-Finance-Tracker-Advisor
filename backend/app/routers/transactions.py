"""
FinSage AI — Transactions CRUD, Search, Filtering, Sorting & Pagination Router
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import (
    PaginatedTransactionsResponse,
    TransactionCreate,
    TransactionResponse,
    TransactionUpdate,
)

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])


def _to_response(tx: Transaction) -> TransactionResponse:
    return TransactionResponse(
        id=tx.id,
        user_id=tx.user_id,
        type=tx.type,
        category=tx.category,
        description=tx.description,
        merchant=tx.merchant,
        amount=float(tx.amount),
        date=tx.date,
        is_recurring=tx.is_recurring,
        category_confidence=tx.category_confidence,
        receipt_id=tx.receipt_id,
        created_at=tx.created_at,
    )


@router.get("", response_model=PaginatedTransactionsResponse)
def list_transactions(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=1000),
    type: Optional[str] = Query(default=None, pattern="^(income|expense)$"),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    sort_by: str = Query(default="date", pattern="^(date|amount|category|created_at)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Transaction).filter(Transaction.user_id == current_user.id)

    if type:
        query = query.filter(Transaction.type == type)
    if category:
        query = query.filter(Transaction.category == category)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Transaction.description.ilike(term),
                Transaction.category.ilike(term),
                Transaction.merchant.ilike(term),
            )
        )
    if start_date:
        query = query.filter(Transaction.date >= start_date)
    if end_date:
        query = query.filter(Transaction.date <= end_date)

    sort_col = {
        "date": Transaction.date,
        "amount": Transaction.amount,
        "category": Transaction.category,
        "created_at": Transaction.created_at,
    }[sort_by]
    order_fn = desc if sort_order == "desc" else asc
    query = query.order_by(order_fn(sort_col), desc(Transaction.id))

    total = query.count()
    pages = max(1, math.ceil(total / per_page)) if total > 0 else 0
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return PaginatedTransactionsResponse(
        transactions=[_to_response(t) for t in items],
        total=total,
        pages=pages,
        current_page=page,
        per_page=per_page,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    category = (payload.category or "").strip()
    confidence = None

    if not category or category.lower() == "auto":
        if payload.type == "income":
            category = "Salary"
        else:
            from app.ml.categorization_service import categorize_description

            pred = categorize_description(payload.description, payload.amount)
            category = pred.get("predicted_category") or "Other"
            confidence = pred.get("confidence")

    tx = Transaction(
        user_id=current_user.id,
        type=payload.type,
        category=category,
        description=payload.description,
        merchant=payload.merchant.strip() if payload.merchant else None,
        amount=Decimal(str(round(payload.amount, 2))),
        date=payload.date,
        is_recurring=payload.is_recurring,
        category_confidence=confidence,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return {
        "message": "Transaction created successfully",
        "transaction": _to_response(tx).model_dump(mode="json"),
    }


@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return _to_response(tx)


@router.put("/{transaction_id}")
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    if payload.type is not None:
        tx.type = payload.type
    if payload.category is not None:
        tx.category = payload.category.strip()
    if payload.description is not None:
        tx.description = payload.description.strip()
    if payload.merchant is not None:
        tx.merchant = payload.merchant.strip() or None
    if payload.amount is not None:
        tx.amount = Decimal(str(round(payload.amount, 2)))
    if payload.date is not None:
        tx.date = payload.date
    if payload.is_recurring is not None:
        tx.is_recurring = payload.is_recurring

    db.commit()
    db.refresh(tx)
    return {
        "message": "Transaction updated successfully",
        "transaction": _to_response(tx).model_dump(mode="json"),
    }


@router.delete("/{transaction_id}")
def delete_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    db.delete(tx)
    db.commit()
    return {"message": "Transaction deleted successfully"}
