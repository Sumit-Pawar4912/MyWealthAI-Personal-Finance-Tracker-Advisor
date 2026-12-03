"""
FinSage AI — Comprehensive Isolated Pytest Suite
Uses an isolated temporary SQLite database so production PostgreSQL data is never touched.
"""

from __future__ import annotations

import io
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import cv2
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["ENVIRONMENT"] = "testing"
os.environ["SECRET_KEY"] = "test-secret-key-for-finsage-ai-pytest-suite-32chars"
TEST_DB_PATH = BACKEND_DIR / "tests" / "test_finsage.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from app.database.base import Base  # noqa: E402
from app.database.connection import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass@123"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "first_name": "Test", "last_name": "User"},
    )
    assert reg.status_code in (201, 409)
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    token = login.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_model_status(client: TestClient):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["app"] == "FinSage AI"
    assert h.json()["ml_models_loaded"] >= 4

    headers = _register_and_login(client, "status_user@finsage.ai")
    ms = client.get("/api/v1/ml/model-status", headers=headers)
    assert ms.status_code == 200
    assert ms.json()["models_loaded"] >= 4


def test_auth_and_user_isolation(client: TestClient):
    h_a = _register_and_login(client, "user_a@finsage.ai")
    h_b = _register_and_login(client, "user_b@finsage.ai")

    # User A creates a transaction
    tx_res = client.post(
        "/api/v1/transactions",
        json={
            "type": "expense",
            "category": "Food",
            "description": "Swiggy lunch",
            "amount": 350.0,
            "date": date.today().isoformat(),
        },
        headers=h_a,
    )
    assert tx_res.status_code == 201
    tx_id = tx_res.json()["transaction"]["id"]

    # User B cannot read, update, or delete User A's transaction
    assert client.get(f"/api/v1/transactions/{tx_id}", headers=h_b).status_code == 404
    assert client.put(f"/api/v1/transactions/{tx_id}", json={"amount": 999}, headers=h_b).status_code == 404
    assert client.delete(f"/api/v1/transactions/{tx_id}", headers=h_b).status_code == 404


def test_ml_categorization_forecast_anomaly_health(client: TestClient):
    headers = _register_and_login(client, "ml_user@finsage.ai")
    today = date.today()

    # Seed realistic multi-week transactions
    txs = [
        ("income", "Salary", "Monthly salary", 60000, today - timedelta(days=35)),
        ("income", "Salary", "Monthly salary", 60000, today - timedelta(days=5)),
        ("expense", "Bills", "Netflix subscription", 649, today - timedelta(days=62)),
        ("expense", "Bills", "Netflix subscription", 649, today - timedelta(days=32)),
        ("expense", "Bills", "Netflix subscription", 649, today - timedelta(days=2)),
        ("expense", "Food", "Swiggy dinner", 420, today - timedelta(days=25)),
        ("expense", "Food", "Grocery store", 1200, today - timedelta(days=18)),
        ("expense", "Travel", "Metro card recharge", 500, today - timedelta(days=12)),
        ("expense", "Shopping", "Amazon electronics", 18500, today - timedelta(days=3)),
    ]
    for tp, cat, desc, amt, dt in txs:
        r = client.post(
            "/api/v1/transactions",
            json={"type": tp, "category": cat, "description": desc, "amount": amt, "date": dt.isoformat()},
            headers=headers,
        )
        assert r.status_code == 201

    cat_res = client.post("/api/v1/ml/categorize", json={"description": "Zomato masala dosa"}, headers=headers)
    assert cat_res.status_code == 200
    assert cat_res.json()["predicted_category"] == "Food"
    assert cat_res.json()["model_used"] is True

    risk_res = client.post("/api/v1/ml/overspending-risk", json={"days": 30}, headers=headers)
    assert risk_res.status_code == 200
    assert risk_res.json()["model_used"] is True

    fc_res = client.post("/api/v1/ml/forecast", json={"horizon": "monthly", "periods": 2}, headers=headers)
    assert fc_res.status_code == 200
    assert fc_res.json()["model_used"] is True
    assert len(fc_res.json()["forecasts"]) == 2

    anom_res = client.post("/api/v1/ml/anomaly-detection", json={"days": 60}, headers=headers)
    assert anom_res.status_code == 200
    assert anom_res.json()["model_used"] is True

    health_res = client.get("/api/v1/financial-health/score", headers=headers)
    assert health_res.status_code == 200
    assert 0 <= health_res.json()["score"] <= 100

    subs_res = client.post("/api/v1/subscriptions/detect", headers=headers)
    assert subs_res.status_code == 200
    assert subs_res.json()["active_count"] >= 1


def test_budgets_goals_investments_reports_chat_receipt(client: TestClient):
    headers = _register_and_login(client, "full_user@finsage.ai")

    # Budget
    b_res = client.post(
        "/api/v1/budgets",
        json={"name": "Food Cap", "category": "Food", "period_type": "monthly", "amount_limit": 5000},
        headers=headers,
    )
    assert b_res.status_code == 201
    assert len(client.get("/api/v1/budgets", headers=headers).json()["budgets"]) == 1

    # Goal
    g_res = client.post(
        "/api/v1/goals",
        json={
            "name": "Emergency Fund",
            "target_amount": 50000,
            "current_amount": 10000,
            "target_date": (date.today() + timedelta(days=180)).isoformat(),
        },
        headers=headers,
    )
    assert g_res.status_code == 201
    gid = g_res.json()["id"]
    c_res = client.post(f"/api/v1/goals/{gid}/contribute", json={"amount": 5000}, headers=headers)
    assert c_res.status_code == 200
    assert c_res.json()["current_amount"] == 15000.0

    # Investment SIP
    inv_res = client.post(
        "/api/v1/investments/calculate",
        json={"calc_type": "sip", "monthly_investment": 5000, "annual_rate_pct": 12, "years": 5},
        headers=headers,
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["estimated_value"] > inv_res.json()["total_invested"]

    # Chat
    chat_res = client.post("/api/v1/chat", json={"message": "What is my current balance?"}, headers=headers)
    assert chat_res.status_code == 200
    assert chat_res.json()["success"] is True

    # Reports CSV & PDF
    csv_res = client.get("/api/v1/reports/export?format=csv", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]

    pdf_res = client.get("/api/v1/reports/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # Receipt OCR upload + duplicate detection
    img = np.full((120, 300, 3), 255, dtype=np.uint8)
    _, buf = cv2.imencode(".png", img)
    files = {"file": ("receipt.png", io.BytesIO(buf.tobytes()), "image/png")}
    rec_res = client.post("/api/v1/receipts/scan", files=files, headers=headers)
    assert rec_res.status_code == 201
    assert rec_res.json()["duplicate_detected"] is False
    rec_id = rec_res.json()["receipt"]["id"]

    # Duplicate upload
    files2 = {"file": ("receipt.png", io.BytesIO(buf.tobytes()), "image/png")}
    dup_res = client.post("/api/v1/receipts/scan", files=files2, headers=headers)
    assert dup_res.status_code == 201
    assert dup_res.json()["duplicate_detected"] is True

    # Confirm receipt
    conf_res = client.post(
        f"/api/v1/receipts/{rec_id}/confirm",
        json={
            "merchant": "DMart",
            "date": date.today().isoformat(),
            "total_amount": 850.0,
            "tax_amount": 40.0,
            "category": "Food",
        },
        headers=headers,
    )
    assert conf_res.status_code == 200
    assert conf_res.json()["transaction"]["amount"] == 850.0
