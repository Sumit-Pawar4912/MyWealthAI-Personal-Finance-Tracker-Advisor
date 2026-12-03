"""
FinSage AI — ML Feature Extraction & Input Validation Utilities
Filters strictly by Transaction.date (never created_at).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.budget import Budget
from app.models.transaction import Transaction


STANDARD_CATEGORIES = [
    "Food",
    "Shopping",
    "Travel",
    "Healthcare",
    "Education",
    "Entertainment",
    "Bills",
    "Other",
]

CATEGORY_ALIASES = {
    "food & dining": "Food",
    "food & drinks": "Food",
    "food": "Food",
    "dining": "Food",
    "groceries": "Food",
    "transportation": "Travel",
    "transport": "Travel",
    "travel": "Travel",
    "bills & fees": "Bills",
    "utilities": "Bills",
    "bills": "Bills",
    "shopping": "Shopping",
    "healthcare": "Healthcare",
    "medical": "Healthcare",
    "education": "Education",
    "entertainment": "Entertainment",
    "other": "Other",
    "uncategorized": "Other",
}


def normalize_category(cat: str | None) -> str:
    if not cat:
        return "Other"
    c = cat.strip().lower()
    if c in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[c]
    for std in STANDARD_CATEGORIES:
        if std.lower() in c:
            return std
    return "Other"


def fetch_user_transactions(
    db: Session,
    user_id: int,
    days: int | None = None,
    tx_type: str | None = None,
) -> List[Transaction]:
    query = db.query(Transaction).filter(Transaction.user_id == user_id)
    if days is not None:
        cutoff = datetime.now(timezone.utc).date() - timedelta(days=days)
        query = query.filter(Transaction.date >= cutoff)
    if tx_type is not None:
        query = query.filter(Transaction.type == tx_type)
    return query.order_by(Transaction.date.asc(), Transaction.id.asc()).all()


def build_overspending_features(transactions: List[Transaction]) -> Tuple[Dict[str, float], bool]:
    """Compute the 6 features expected by existing overspending_risk_model.pkl."""
    if not transactions:
        return {
            "total_income": 0.0,
            "total_expense": 0.0,
            "expense_ratio": 0.0,
            "savings_rate": 0.0,
            "food_pct": 0.0,
            "shopping_pct": 0.0,
        }, False

    expenses = [float(t.amount) for t in transactions if t.type == "expense"]
    incomes = [float(t.amount) for t in transactions if t.type == "income"]
    total_expense = float(sum(expenses))
    total_income = float(sum(incomes))

    denom = total_income if total_income > 0 else 1.0
    expense_ratio = total_expense / denom if total_income > 0 else (1.5 if total_expense > 0 else 0.0)
    savings_rate = (total_income - total_expense) / denom if total_income > 0 else (-0.5 if total_expense > 0 else 0.0)

    food_amt = 0.0
    shopping_amt = 0.0
    for t in transactions:
        if t.type != "expense":
            continue
        cat_l = (t.category or "").lower()
        if any(k in cat_l for k in ("food", "restaurant", "dining", "meal", "drink", "grocery")):
            food_amt += float(t.amount)
        elif any(k in cat_l for k in ("shop", "retail", "cloth", "fashion")):
            shopping_amt += float(t.amount)

    food_pct = (food_amt / total_expense) if total_expense > 0 else 0.0
    shopping_pct = (shopping_amt / total_expense) if total_expense > 0 else 0.0

    features = {
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "expense_ratio": round(expense_ratio, 4),
        "savings_rate": round(savings_rate, 4),
        "food_pct": round(food_pct, 4),
        "shopping_pct": round(shopping_pct, 4),
    }
    return features, (len(transactions) >= 2 and (total_income > 0 or total_expense > 0))


def build_health_score_features(
    db: Session,
    user_id: int,
    target_month: str | None = None,
) -> Tuple[Dict[str, float], Dict[str, Any], str]:
    """
    Build behavioral features for ML Financial Health Score.
    Returns (feature_dict, raw_context, data_sufficiency).
    """
    today = datetime.now(timezone.utc).date()
    if target_month:
        y, m = map(int, target_month.split("-"))
        m_start = date(y, m, 1)
    else:
        m_start = date(today.year, today.month, 1)
    m_end = date(m_start.year + 1, 1, 1) if m_start.month == 12 else date(m_start.year, m_start.month + 1, 1)

    month_txs = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id, Transaction.date >= m_start, Transaction.date < m_end)
        .all()
    )
    all_txs = fetch_user_transactions(db, user_id, days=180)
    if not month_txs and all_txs:
        # Use most recent active month when current calendar month has no entries yet
        latest_date = max(t.date for t in all_txs)
        m_start = date(latest_date.year, latest_date.month, 1)
        m_end = date(m_start.year + 1, 1, 1) if m_start.month == 12 else date(m_start.year, m_start.month + 1, 1)
        month_txs = [t for t in all_txs if m_start <= t.date < m_end]

    if len(all_txs) < 3 and len(month_txs) < 2:
        return {}, {
            "period_month": m_start.strftime("%Y-%m"),
            "transaction_count": len(all_txs),
        }, "insufficient_data"

    income = sum(float(t.amount) for t in month_txs if t.type == "income")
    expense = sum(float(t.amount) for t in month_txs if t.type == "expense")
    if income == 0:
        # Check trailing 90 days income as baseline if current month only has expenses
        recent_incomes = [float(t.amount) for t in all_txs if t.type == "income"]
        income_baseline = float(np.mean(recent_incomes)) if recent_incomes else 0.0
    else:
        income_baseline = income

    savings_rate = ((income_baseline - expense) / income_baseline) if income_baseline > 0 else (-0.5 if expense > 0 else 0.0)
    expense_ratio = (expense / income_baseline) if income_baseline > 0 else (1.5 if expense > 0 else 0.0)

    # Budget adherence ratio
    budgets = db.query(Budget).filter(Budget.user_id == user_id, Budget.is_active.is_(True)).all()
    if budgets:
        adherence_scores = []
        for b in budgets:
            limit_val = float(b.amount_limit)
            if limit_val <= 0:
                continue
            if b.category.lower() == "all":
                spent = expense
            else:
                spent = sum(
                    float(t.amount)
                    for t in month_txs
                    if t.type == "expense" and normalize_category(t.category) == normalize_category(b.category)
                )
            adherence_scores.append(min(1.5, spent / limit_val))
        budget_utilization = float(np.mean(adherence_scores)) if adherence_scores else 0.75
    else:
        # Neutral ratio relative to expense_ratio when no explicit budgets configured
        budget_utilization = min(1.5, max(0.3, expense_ratio))

    # Recurring obligation share
    recurring_exp = sum(float(t.amount) for t in month_txs if t.type == "expense" and t.is_recurring)
    recurring_ratio = (recurring_exp / income_baseline) if income_baseline > 0 else 0.0

    # Spending volatility across weeks
    exp_rows = [{"date": t.date, "amount": float(t.amount)} for t in all_txs if t.type == "expense"]
    if len(exp_rows) >= 4:
        df = pd.DataFrame(exp_rows)
        df["week"] = pd.to_datetime(df["date"]).dt.to_period("W")
        weekly_sums = df.groupby("week")["amount"].sum()
        mean_w = float(weekly_sums.mean()) if len(weekly_sums) > 0 else 0.0
        std_w = float(weekly_sums.std(ddof=0)) if len(weekly_sums) > 1 else 0.0
        volatility_cv = min(2.0, std_w / mean_w) if mean_w > 0 else 0.5
    else:
        volatility_cv = 0.5

    # Discretionary share (Shopping + Entertainment + Travel + Food dining)
    discretionary_amt = sum(
        float(t.amount)
        for t in month_txs
        if t.type == "expense" and normalize_category(t.category) in {"Shopping", "Entertainment"}
    )
    discretionary_share = (discretionary_amt / expense) if expense > 0 else 0.0

    sufficiency = "sufficient" if (len(all_txs) >= 5 and income_baseline > 0) else "limited"

    features = {
        "savings_rate": float(np.clip(savings_rate, -1.0, 1.0)),
        "expense_ratio": float(np.clip(expense_ratio, 0.0, 2.5)),
        "budget_utilization": float(np.clip(budget_utilization, 0.0, 2.0)),
        "recurring_ratio": float(np.clip(recurring_ratio, 0.0, 1.0)),
        "volatility_cv": float(np.clip(volatility_cv, 0.0, 2.0)),
        "discretionary_share": float(np.clip(discretionary_share, 0.0, 1.0)),
    }
    context = {
        "period_month": m_start.strftime("%Y-%m"),
        "income": round(income_baseline, 2),
        "expense": round(expense, 2),
        "transaction_count": len(month_txs),
        "total_history_count": len(all_txs),
        "has_budgets": len(budgets) > 0,
    }
    return features, context, sufficiency
