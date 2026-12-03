"""
FinSage AI — RAG-Powered AI Financial Assistant
Uses LangChain + Groq LLaMA 3.3 + FAISS user-scoped retrieval over verified
financial transactions, budgets, goals, subscriptions, anomalies, and ML predictions.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

import faiss
import numpy as np
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.ml.anomaly_service import detect_user_anomalies
from app.ml.forecasting_service import forecast_user_spending
from app.ml.health_score_service import compute_financial_health
from app.ml.prediction_service import predict_overspending_risk
from app.ml.subscription_service import summarize_subscriptions
from app.models.budget import Budget
from app.models.engagement import ChatConversation, ChatMessage
from app.models.goal import FinancialGoal
from app.models.transaction import Transaction


SUGGESTED_QUESTIONS = [
    "How much did I spend this month?",
    "Which category has the highest expenses?",
    "Predict my expenses for next month",
    "Am I likely to exceed my budget?",
    "Show my recurring payments",
    "Why did my financial health score change?",
    "Compare this month and last month",
    "What are my unusual transactions?",
]


def _build_user_financial_context(db: Session, user_id: int) -> Dict[str, Any]:
    today = datetime.now(timezone.utc).date()
    cur_start = date(today.year, today.month, 1)
    prev_month = today.month - 1 or 12
    prev_year = today.year if today.month > 1 else today.year - 1
    prev_start = date(prev_year, prev_month, 1)

    all_txs = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .all()
    )

    cur_txs = [t for t in all_txs if t.date >= cur_start]
    prev_txs = [t for t in all_txs if prev_start <= t.date < cur_start]

    cur_income = sum(float(t.amount) for t in cur_txs if t.type == "income")
    cur_expense = sum(float(t.amount) for t in cur_txs if t.type == "expense")
    prev_expense = sum(float(t.amount) for t in prev_txs if t.type == "expense")

    total_income = sum(float(t.amount) for t in all_txs if t.type == "income")
    total_expense = sum(float(t.amount) for t in all_txs if t.type == "expense")

    cat_totals: Dict[str, float] = {}
    for t in cur_txs or all_txs:
        if t.type == "expense":
            cat_totals[t.category] = round(cat_totals.get(t.category, 0.0) + float(t.amount), 2)
    top_category = max(cat_totals, key=cat_totals.get) if cat_totals else "N/A"

    budgets = db.query(Budget).filter(Budget.user_id == user_id, Budget.is_active.is_(True)).all()
    goals = db.query(FinancialGoal).filter(FinancialGoal.user_id == user_id).all()
    subs = summarize_subscriptions(db, user_id)
    risk = predict_overspending_risk(db, user_id, days=30)
    health = compute_financial_health(db, user_id, persist=False)
    forecast = forecast_user_spending(db, user_id, horizon="monthly", periods=1)
    anomalies = detect_user_anomalies(db, user_id, days=60, persist=False)

    return {
        "current_month": cur_start.strftime("%Y-%m"),
        "current_month_income": round(cur_income, 2),
        "current_month_expense": round(cur_expense, 2),
        "previous_month_expense": round(prev_expense, 2),
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "total_savings": round(total_income - total_expense, 2),
        "transaction_count": len(all_txs),
        "top_category": top_category,
        "category_totals": cat_totals,
        "budgets_count": len(budgets),
        "goals_count": len(goals),
        "subscriptions_monthly": subs["monthly_estimated_cost"],
        "subscriptions_count": subs["active_count"],
        "overspending_risk": risk.get("risk_label"),
        "health_score": health.get("score"),
        "next_month_forecast": (forecast["forecasts"][0]["predicted"] if forecast.get("forecasts") else None),
        "anomalies_count": anomalies.get("count", 0),
        "all_txs": all_txs,
        "budgets": budgets,
        "goals": goals,
        "subs": subs,
        "anomalies": anomalies.get("anomalies", []),
    }


def _retrieve_relevant_documents(query: str, ctx: Dict[str, Any], top_k: int = 8) -> List[str]:
    """Build a user-isolated FAISS index over the user's financial records and retrieve top_k matches."""
    docs: List[str] = []
    for t in ctx["all_txs"][:120]:
        docs.append(
            f"Transaction {t.date.isoformat()}: {t.type.upper()} ₹{float(t.amount):,.2f} in {t.category} — {t.description}"
        )
    for b in ctx["budgets"]:
        docs.append(f"Budget '{b.name}' ({b.period_type}, {b.category}): limit ₹{float(b.amount_limit):,.2f}")
    for g in ctx["goals"]:
        docs.append(
            f"Goal '{g.name}': saved ₹{float(g.current_amount):,.2f} of ₹{float(g.target_amount):,.2f} by {g.target_date.isoformat()}"
        )
    for s in ctx["subs"].get("subscriptions", []):
        docs.append(
            f"Recurring {s['cadence']} payment '{s['merchant_name']}': ₹{s['last_amount']:,.2f}, next due {s['next_expected_date']}"
        )
    for a in ctx["anomalies"][:10]:
        docs.append(
            f"Anomaly ({a['severity']}): {a['description']} ₹{a['amount']:,.2f} on {a['date']} — {a['explanation']}"
        )

    if not docs:
        return []

    vectorizer = TfidfVectorizer(max_features=256, stop_words="english")
    matrix = vectorizer.fit_transform(docs + [query]).toarray().astype("float32")
    doc_vecs = matrix[:-1]
    q_vec = matrix[-1:]

    faiss.normalize_L2(doc_vecs)
    faiss.normalize_L2(q_vec)

    index = faiss.IndexFlatIP(doc_vecs.shape[1])
    index.add(doc_vecs)
    k = min(top_k, len(docs))
    _, indices = index.search(q_vec, k)
    return [docs[int(idx)] for idx in indices[0] if 0 <= int(idx) < len(docs)]


def _detect_intent(message: str) -> str:
    m = message.lower()
    if any(w in m for w in ("predict", "forecast", "next month")):
        return "forecast"
    if any(w in m for w in ("health", "score")):
        return "health_score"
    if any(w in m for w in ("anomal", "unusual", "suspicious", "duplicate")):
        return "anomaly"
    if any(w in m for w in ("subscri", "recurring", "bill")):
        return "subscriptions"
    if any(w in m for w in ("budget", "exceed", "limit")):
        return "budget"
    if any(w in m for w in ("spend", "spent", "expense")):
        return "spending"
    if any(w in m for w in ("income", "earn", "salary")):
        return "income"
    if any(w in m for w in ("save", "saving", "goal", "balance")):
        return "savings"
    return "general"


def _deterministic_fallback(intent: str, ctx: Dict[str, Any]) -> str:
    if intent == "forecast":
        if ctx["next_month_forecast"] is not None:
            return f"Based on your historical spending patterns, FinSage AI's forecasting model estimates next month's expenses at ₹{ctx['next_month_forecast']:,.2f}."
        return "There is not enough weekly transaction history yet to generate an ML spending forecast."
    if intent == "health_score":
        if ctx["health_score"] is not None:
            return f"Your current AI Financial Health Score is {ctx['health_score']}/100, with overspending risk classified as '{ctx['overspending_risk']}'."
        return "Add at least 3 transactions so FinSage AI can compute your Financial Health Score."
    if intent == "anomaly":
        if ctx["anomalies_count"] > 0:
            top = ctx["anomalies"][0]
            return f"FinSage AI detected {ctx['anomalies_count']} unusual transaction(s). Most notable: {top['description']} (₹{top['amount']:,.2f} on {top['date']}) — {top['explanation']}."
        return "No unusual transactions were detected in your recent 60-day history."
    if intent == "subscriptions":
        return f"You have {ctx['subscriptions_count']} active recurring payment(s) totaling an estimated ₹{ctx['subscriptions_monthly']:,.2f}/month."
    if intent == "spending":
        return f"This month ({ctx['current_month']}) you spent ₹{ctx['current_month_expense']:,.2f} (last month: ₹{ctx['previous_month_expense']:,.2f}). Top category: {ctx['top_category']}."
    if intent == "income":
        return f"Your recorded income this month is ₹{ctx['current_month_income']:,.2f}, and all-time recorded income is ₹{ctx['total_income']:,.2f}."
    return (
        f"Your cumulative balance is ₹{ctx['total_savings']:,.2f} across {ctx['transaction_count']} transactions. "
        f"This month's expenses are ₹{ctx['current_month_expense']:,.2f}, and your top category is {ctx['top_category']}."
    )


def process_chat_message(
    db: Session,
    user_id: int,
    message: str,
    conversation_id: Optional[int] = None,
) -> Dict[str, Any]:
    if conversation_id:
        conv = (
            db.query(ChatConversation)
            .filter(ChatConversation.id == conversation_id, ChatConversation.user_id == user_id)
            .first()
        )
    else:
        conv = None

    if not conv:
        conv = ChatConversation(user_id=user_id, title=message[:60])
        db.add(conv)
        db.commit()
        db.refresh(conv)

    user_msg = ChatMessage(conversation_id=conv.id, user_id=user_id, role="user", content=message)
    db.add(user_msg)
    db.commit()

    ctx = _build_user_financial_context(db, user_id)
    retrieved = _retrieve_relevant_documents(message, ctx, top_k=8)
    intent = _detect_intent(message)

    reply_text = None
    if settings.GROQ_API_KEY:
        try:
            llm = ChatGroq(
                api_key=settings.GROQ_API_KEY,
                model=settings.GROQ_MODEL,
                temperature=0.4,
                max_tokens=500,
            )
            system_prompt = (
                "You are FinSage AI, an intelligent personal finance assistant. "
                "Answer ONLY using the verified user financial summary and retrieved records below. "
                "Use Indian Rupee (₹) formatting. Never fabricate numbers, and never present educational guidance as regulated investment advice."
            )
            context_block = (
                f"Verified User Summary ({ctx['current_month']}):\n"
                f"- Current Month Income: ₹{ctx['current_month_income']:,.2f}\n"
                f"- Current Month Expense: ₹{ctx['current_month_expense']:,.2f}\n"
                f"- Previous Month Expense: ₹{ctx['previous_month_expense']:,.2f}\n"
                f"- All-Time Net Balance: ₹{ctx['total_savings']:,.2f} ({ctx['transaction_count']} transactions)\n"
                f"- Top Category: {ctx['top_category']}\n"
                f"- ML Financial Health Score: {ctx['health_score']}\n"
                f"- ML Overspending Risk: {ctx['overspending_risk']}\n"
                f"- ML Next-Month Expense Forecast: {ctx['next_month_forecast']}\n"
                f"- Active Recurring Payments: {ctx['subscriptions_count']} (~₹{ctx['subscriptions_monthly']:,.2f}/mo)\n"
                f"- Detected Anomalies (60d): {ctx['anomalies_count']}\n\n"
                f"Retrieved Records:\n" + ("\n".join(f"- {d}" for d in retrieved) if retrieved else "- No matching records")
            )
            resp = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"{context_block}\n\nUser Question: {message}"),
            ])
            reply_text = str(resp.content).strip()
        except Exception as exc:
            logger.warning("Groq LangChain invocation failed: %s", type(exc).__name__)

    if not reply_text:
        reply_text = _deterministic_fallback(intent, ctx)

    summary_snapshot = {
        "current_month_expense": ctx["current_month_expense"],
        "current_month_income": ctx["current_month_income"],
        "total_savings": ctx["total_savings"],
        "top_category": ctx["top_category"],
        "health_score": ctx["health_score"],
        "overspending_risk": ctx["overspending_risk"],
    }
    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        user_id=user_id,
        role="assistant",
        content=reply_text,
        intent=intent,
        context_summary=summary_snapshot,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "success": True,
        "conversation_id": conv.id,
        "message_id": assistant_msg.id,
        "response": reply_text,
        "intent": intent,
        "retrieved_count": len(retrieved),
        "data": summary_snapshot,
        "timestamp": assistant_msg.created_at.isoformat(),
    }
