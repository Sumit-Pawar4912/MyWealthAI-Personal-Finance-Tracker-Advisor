"""
FinSage AI — Recurring Payment & Subscription Detection Service
Detects periodic payments using temporal clustering & amount similarity.
Does not claim to cancel or block subscriptions.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.models.analytics import RecurringPayment
from app.models.engagement import Notification
from app.models.transaction import Transaction


def _normalize_merchant_key(tx: Transaction) -> str:
    raw = (tx.merchant or tx.description or "").strip().lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:80] if cleaned else f"category:{tx.category.lower()}"


def _classify_cadence(avg_interval_days: float) -> tuple[str, int] | None:
    if 5 <= avg_interval_days <= 9:
        return ("weekly", 7)
    if 24 <= avg_interval_days <= 36:
        return ("monthly", 30)
    if 80 <= avg_interval_days <= 100:
        return ("quarterly", 90)
    if 350 <= avg_interval_days <= 380:
        return ("annual", 365)
    return None


def detect_recurring_payments(db: Session, user_id: int) -> Dict[str, Any]:
    expenses = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .order_by(Transaction.date.asc(), Transaction.id.asc())
        .all()
    )

    groups: Dict[str, List[Transaction]] = {}
    for tx in expenses:
        key = _normalize_merchant_key(tx)
        groups.setdefault(key, []).append(tx)

    detected_items: List[RecurringPayment] = []
    today = datetime.now(timezone.utc).date()

    for key, txs in groups.items():
        if len(txs) < 2:
            continue

        # Sort chronologically and compute intervals
        txs_sorted = sorted(txs, key=lambda x: x.date)
        intervals = [
            (txs_sorted[i].date - txs_sorted[i - 1].date).days
            for i in range(1, len(txs_sorted))
            if (txs_sorted[i].date - txs_sorted[i - 1].date).days > 0
        ]
        if not intervals:
            continue

        avg_interval = float(np.median(intervals))
        cadence_info = _classify_cadence(avg_interval)
        if not cadence_info:
            continue

        cadence, step_days = cadence_info
        amounts = [float(t.amount) for t in txs_sorted]
        avg_amt = float(np.mean(amounts))
        std_amt = float(np.std(amounts))
        cv_amt = std_amt / avg_amt if avg_amt > 0 else 1.0

        # Require reasonable amount consistency (within 35% CV)
        if cv_amt > 0.35:
            continue

        last_amt = amounts[-1]
        prev_amt = amounts[-2]
        price_change_pct = ((last_amt - prev_amt) / prev_amt * 100.0) if prev_amt > 0 else 0.0

        last_date = txs_sorted[-1].date
        next_date = last_date + timedelta(days=step_days)
        while next_date < today - timedelta(days=3):
            next_date += timedelta(days=step_days)

        interval_std = float(np.std(intervals)) if len(intervals) > 1 else 2.0
        confidence = round(float(np.clip(0.95 - (cv_amt * 0.6) - (interval_std / 30.0) * 0.2, 0.45, 0.99)), 2)

        display_name = (txs_sorted[-1].merchant or txs_sorted[-1].description).strip()[:140]
        category = txs_sorted[-1].category

        # Upsert preserving user_confirmed if previously edited
        existing = (
            db.query(RecurringPayment)
            .filter(
                RecurringPayment.user_id == user_id,
                RecurringPayment.merchant_name.ilike(display_name),
            )
            .first()
        )
        if existing:
            if existing.user_confirmed is False:
                continue
            existing.cadence = cadence
            existing.average_amount = Decimal(str(round(avg_amt, 2)))
            existing.last_amount = Decimal(str(round(last_amt, 2)))
            existing.price_change_pct = round(price_change_pct, 2)
            existing.last_paid_date = last_date
            existing.next_expected_date = next_date
            existing.occurrence_count = len(txs_sorted)
            existing.confidence = confidence
            item = existing
        else:
            item = RecurringPayment(
                user_id=user_id,
                merchant_name=display_name,
                category=category,
                cadence=cadence,
                average_amount=Decimal(str(round(avg_amt, 2))),
                last_amount=Decimal(str(round(last_amt, 2))),
                price_change_pct=round(price_change_pct, 2),
                last_paid_date=last_date,
                next_expected_date=next_date,
                occurrence_count=len(txs_sorted),
                confidence=confidence,
            )
            db.add(item)

        # Mark source transactions as recurring
        for t in txs_sorted:
            t.is_recurring = True

        detected_items.append(item)

        # Create upcoming payment notification if due within 7 days
        days_until = (next_date - today).days
        if 0 <= days_until <= 7:
            existing_notif = (
                db.query(Notification)
                .filter(
                    Notification.user_id == user_id,
                    Notification.notification_type == "subscription",
                    Notification.title == f"Upcoming Payment: {display_name}",
                    Notification.is_read.is_(False),
                )
                .first()
            )
            if not existing_notif:
                db.add(
                    Notification(
                        user_id=user_id,
                        title=f"Upcoming Payment: {display_name}",
                        message=f"Estimated ₹{last_amt:,.2f} {cadence} payment due around {next_date.isoformat()}.",
                        notification_type="subscription",
                        severity="info",
                        action_url="/subscriptions",
                    )
                )

    db.commit()
    return summarize_subscriptions(db, user_id)


def summarize_subscriptions(db: Session, user_id: int) -> Dict[str, Any]:
    rows = (
        db.query(RecurringPayment)
        .filter(RecurringPayment.user_id == user_id)
        .order_by(RecurringPayment.next_expected_date.asc())
        .all()
    )

    monthly_factor = {"weekly": 4.33, "monthly": 1.0, "quarterly": 1.0 / 3.0, "annual": 1.0 / 12.0}
    monthly_total = 0.0
    items = []
    today = datetime.now(timezone.utc).date()

    for r in rows:
        amt = float(r.last_amount)
        if r.is_active and r.user_confirmed is not False:
            monthly_total += amt * monthly_factor.get(r.cadence, 1.0)
        items.append({
            "id": r.id,
            "merchant_name": r.merchant_name,
            "category": r.category,
            "cadence": r.cadence,
            "average_amount": float(r.average_amount),
            "last_amount": amt,
            "price_change_pct": r.price_change_pct,
            "last_paid_date": r.last_paid_date.isoformat(),
            "next_expected_date": r.next_expected_date.isoformat(),
            "days_until_due": (r.next_expected_date - today).days,
            "occurrence_count": r.occurrence_count,
            "confidence": r.confidence,
            "user_confirmed": r.user_confirmed,
            "is_active": r.is_active,
        })

    return {
        "subscriptions": items,
        "active_count": sum(1 for i in items if i["is_active"] and i["user_confirmed"] is not False),
        "monthly_estimated_cost": round(monthly_total, 2),
        "annual_estimated_cost": round(monthly_total * 12.0, 2),
        "note": "FinSage AI identifies recurring patterns from your transaction history; manage cancellations directly with your provider.",
    }
