"""
FinSage AI — Dashboard Summary, Balance & Monthly Trends Router
All arithmetic computations are deterministic from verified DB transactions.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.transaction import Transaction
from app.models.user import User

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


def _month_bounds(month_str: Optional[str]) -> tuple[date, date]:
    if month_str:
        try:
            year_s, month_s = month_str.split("-")
            year, month_num = int(year_s), int(month_s)
            start_d = date(year, month_num, 1)
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid month format, expected YYYY-MM")
    else:
        today = datetime.now(timezone.utc).date()
        year, month_num = today.year, today.month
        start_d = date(year, month_num, 1)

    end_d = date(year + 1, 1, 1) if month_num == 12 else date(year, month_num + 1, 1)
    return start_d, end_d


@router.get("/summary")
def get_dashboard_summary(
    month: Optional[str] = Query(default=None, description="Optional YYYY-MM filter"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start_d, end_d = _month_bounds(month)

    month_txs = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.date >= start_d,
            Transaction.date < end_d,
        )
        .all()
    )
    all_txs = db.query(Transaction).filter(Transaction.user_id == current_user.id).all()

    month_income = sum(float(t.amount) for t in month_txs if t.type == "income")
    month_expense = sum(float(t.amount) for t in month_txs if t.type == "expense")
    month_balance = month_income - month_expense
    savings_rate = (month_balance / month_income * 100.0) if month_income > 0 else 0.0

    total_income = sum(float(t.amount) for t in all_txs if t.type == "income")
    total_expense = sum(float(t.amount) for t in all_txs if t.type == "expense")
    cumulative_balance = total_income - total_expense

    categories: dict[str, float] = {}
    for t in month_txs:
        if t.type == "expense":
            categories[t.category] = round(categories.get(t.category, 0.0) + float(t.amount), 2)

    all_categories: dict[str, float] = {}
    for t in all_txs:
        if t.type == "expense":
            all_categories[t.category] = round(all_categories.get(t.category, 0.0) + float(t.amount), 2)

    return {
        "month": start_d.strftime("%Y-%m"),
        "income": round(month_income, 2),
        "expense": round(month_expense, 2),
        "balance": round(month_balance, 2),
        "cumulative_balance": round(cumulative_balance, 2),
        "total_income_all_time": round(total_income, 2),
        "total_expense_all_time": round(total_expense, 2),
        "savings_rate": round(savings_rate, 2),
        "categories": categories,
        "all_time_categories": all_categories,
        "transaction_count": len(month_txs),
        "total_transactions": len(all_txs),
        "calculation_type": "deterministic_arithmetic",
    }


@router.get("/current-balance")
def get_current_balance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    all_txs = db.query(Transaction).filter(Transaction.user_id == current_user.id).all()
    total_income = sum(float(t.amount) for t in all_txs if t.type == "income")
    total_expense = sum(float(t.amount) for t in all_txs if t.type == "expense")
    return {
        "balance": round(total_income - total_expense, 2),
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
    }


@router.get("/trends")
def get_dashboard_trends(
    months: int = Query(default=6, ge=1, le=24),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    series = []
    monthly_map: dict[str, dict[str, float]] = {}

    for i in range(months - 1, -1, -1):
        month_num = today.month - i
        year = today.year
        while month_num <= 0:
            month_num += 12
            year -= 1
        m_start = date(year, month_num, 1)
        m_end = date(year + 1, 1, 1) if month_num == 12 else date(year, month_num + 1, 1)

        txs = (
            db.query(Transaction)
            .filter(
                Transaction.user_id == current_user.id,
                Transaction.date >= m_start,
                Transaction.date < m_end,
            )
            .all()
        )
        inc = round(sum(float(t.amount) for t in txs if t.type == "income"), 2)
        exp = round(sum(float(t.amount) for t in txs if t.type == "expense"), 2)
        key = f"{year}-{str(month_num).zfill(2)}"
        monthly_map[key] = {"income": inc, "expense": exp, "savings": round(inc - exp, 2)}
        series.append(
            {
                "month": key,
                "label": m_start.strftime("%b %Y"),
                "income": inc,
                "expense": exp,
                "savings": round(inc - exp, 2),
            }
        )

    return {"months": series, "monthly_map": monthly_map}
