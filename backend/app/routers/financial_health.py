"""
FinSage AI — AI Financial Health Score Router
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.ml.health_score_service import compute_financial_health
from app.models.analytics import FinancialHealthHistory
from app.models.user import User

router = APIRouter(prefix="/api/v1/financial-health", tags=["Financial Health"])


@router.get("/score")
def get_health_score(
    month: Optional[str] = Query(default=None, description="Optional YYYY-MM"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_financial_health(db, current_user.id, target_month=month, persist=True)


@router.get("/history")
def get_health_history(
    limit: int = Query(default=12, ge=1, le=36),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FinancialHealthHistory)
        .filter(FinancialHealthHistory.user_id == current_user.id)
        .order_by(FinancialHealthHistory.period_month.asc())
        .limit(limit)
        .all()
    )
    return {
        "history": [
            {
                "period_month": r.period_month,
                "score": r.score,
                "grade": r.grade,
                "model_version": r.model_version,
                "data_sufficiency": r.data_sufficiency,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
