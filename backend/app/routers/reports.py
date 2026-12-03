"""
FinSage AI — Reports Router (Monthly, Annual, Category-wise, CSV & PDF Export)
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.transaction import Transaction
from app.models.user import User
from app.utils.pdf_export import generate_financial_report_pdf

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


def _compute_report_data(db: Session, user_id: int, start_d: date, end_d: date) -> dict:
    txs = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.date >= start_d,
            Transaction.date < end_d,
        )
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .all()
    )
    income = sum(float(t.amount) for t in txs if t.type == "income")
    expense = sum(float(t.amount) for t in txs if t.type == "expense")
    savings = income - expense
    savings_rate = (savings / income * 100.0) if income > 0 else 0.0

    categories: dict[str, float] = {}
    for t in txs:
        if t.type == "expense":
            categories[t.category] = round(categories.get(t.category, 0.0) + float(t.amount), 2)

    return {
        "summary": {
            "income": round(income, 2),
            "expense": round(expense, 2),
            "savings": round(savings, 2),
            "savings_rate": round(savings_rate, 2),
            "transaction_count": len(txs),
        },
        "categories": categories,
        "transactions": [t.to_dict() for t in txs],
    }


@router.get("/monthly")
def get_monthly_report(
    month: Optional[str] = Query(default=None, description="YYYY-MM"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if month:
        try:
            year_s, month_s = month.split("-")
            year, month_num = int(year_s), int(month_s)
            start_d = date(year, month_num, 1)
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid month format, expected YYYY-MM")
    else:
        today = datetime.now(timezone.utc).date()
        year, month_num = today.year, today.month
        start_d = date(year, month_num, 1)

    end_d = date(year + 1, 1, 1) if month_num == 12 else date(year, month_num + 1, 1)
    data = _compute_report_data(db, current_user.id, start_d, end_d)
    return {
        "brand": "FinSage AI",
        "period_type": "monthly",
        "period": start_d.strftime("%Y-%m"),
        **data,
    }


@router.get("/annual")
def get_annual_report(
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_year = year or datetime.now(timezone.utc).year
    start_d = date(target_year, 1, 1)
    end_d = date(target_year + 1, 1, 1)
    data = _compute_report_data(db, current_user.id, start_d, end_d)

    # Monthly breakdown inside the year
    monthly_breakdown = []
    for m in range(1, 13):
        m_str = f"{target_year}-{str(m).zfill(2)}"
        m_txs = [t for t in data["transactions"] if t["date"].startswith(m_str)]
        inc = sum(t["amount"] for t in m_txs if t["type"] == "income")
        exp = sum(t["amount"] for t in m_txs if t["type"] == "expense")
        monthly_breakdown.append({
            "month": m_str,
            "income": round(inc, 2),
            "expense": round(exp, 2),
            "savings": round(inc - exp, 2),
        })

    return {
        "brand": "FinSage AI",
        "period_type": "annual",
        "year": target_year,
        "monthly_breakdown": monthly_breakdown,
        **data,
    }


@router.get("/export")
def export_report(
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    month: Optional[str] = Query(default=None, description="Optional YYYY-MM"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if month:
        try:
            y_s, m_s = month.split("-")
            y_i, m_i = int(y_s), int(m_s)
            start_d = date(y_i, m_i, 1)
            end_d = date(y_i + 1, 1, 1) if m_i == 12 else date(y_i, m_i + 1, 1)
            period_label = month
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid month format, expected YYYY-MM")
    elif year:
        start_d = date(year, 1, 1)
        end_d = date(year + 1, 1, 1)
        period_label = str(year)
    else:
        start_d = date(2000, 1, 1)
        end_d = date(2100, 1, 1)
        period_label = "All-Time"

    data = _compute_report_data(db, current_user.id, start_d, end_d)

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["# FinSage AI Financial Report", f"Period: {period_label}", f"User: {current_user.email}"])
        writer.writerow(["id", "type", "category", "description", "merchant", "amount", "date", "created_at"])
        for t in data["transactions"]:
            writer.writerow([
                t["id"],
                t["type"],
                t["category"],
                t["description"],
                t.get("merchant") or "",
                f"{float(t['amount']):.2f}",
                t["date"],
                t["created_at"],
            ])
        csv_bytes = output.getvalue().encode("utf-8")
        output.close()
        filename = f"finsage_ai_report_{period_label}_{current_user.id}.csv"
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    user_name = f"{current_user.first_name} {current_user.last_name}".strip() or current_user.email
    pdf_bytes = generate_financial_report_pdf(
        user_name=user_name,
        user_email=current_user.email,
        period_label=period_label,
        summary=data["summary"],
        category_breakdown=data["categories"],
        transactions=data["transactions"],
    )
    filename = f"finsage_ai_report_{period_label}_{current_user.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
