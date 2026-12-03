# FinSage AI — Existing Project Audit (`MyWealthAI-Personal-Finance-Tracker`)

**Audit Date:** 2026-12-02  
**Workspace:** `d:\Design Project\project`  
**Target Identity:** **FinSage AI** — *Intelligent Personal Finance & Wealth Management Platform* (*Smarter Money. Better Decisions.*)

---

## 1. Existing Architecture Overview

The existing application (`MyWealthAI`) is a two-tier web application:

- **Backend (`backend/`):** Python Flask 3.0 REST API (`run.py`, `app/__init__.py`) using Flask-SQLAlchemy and PyJWT.
  - **Database Layer:** Configured via `DATABASE_URL` in `backend/.env` (currently pointing to `postgresql+psycopg://...`). A legacy SQLite database also exists at `backend/instance/mywelthai.db`.
  - **Blueprints (`backend/app/routes/`):**
    - `auth_routes.py` (`/api/auth`): `POST /register`, `POST /login`, `GET /verify`, `GET /profile`, `PUT /profile`
    - `transaction_routes.py` (`/api/transactions`): `POST ''`, `GET ''`, `GET /<id>`, `PUT /<id>`, `DELETE /<id>`
    - `dashboard_routes.py` (`/api/dashboard`): `GET /summary`, `GET /current-balance`, `GET /monthly-data`
    - `advice_routes.py` (`/api/advice`): `GET ''` (rule-based advice on current-month transactions)
    - `analytics_routes.py` (`/api/analytics`): `GET /spending-trends`, `GET /spending-prediction`, `GET /spending-by-category`, `GET /anomalies`, `GET /recommendations`, `GET /overspending-risk`
    - `chatbot_routes.py` (`/api/chatbot`): `POST /message`, `GET /health`
    - `admin_routes.py` (`/api/admin`): `GET /users`, `GET /users/<id>`, `POST /users/<id>/reset-password`, `POST /users/<id>/toggle-admin`, `DELETE /users/<id>`, `GET /stats`
    - `report_routes.py` (`/api/report`): `GET /transactions?format=csv`
- **Frontend (`frontend/`):** React 18.2 + Vite 5 + JavaScript (`jsx`) + Tailwind CSS 3 + Chart.js (`react-chartjs-2`) + Axios.
  - **Pages (`frontend/src/pages/`):** `Home.jsx`, `Login.jsx`, `Register.jsx`, `Dashboard.jsx`, `AddTransaction.jsx`, `AIAdvice.jsx`, `Analytics.jsx`, `Chat.jsx`, `Profile.jsx`, `AdminDashboard.jsx`.
  - **Layout & Components:** `Layout.jsx`, `Navbar.jsx`, `Sidebar.jsx`, `ProtectedRoute.jsx`, `BalanceCard.jsx`, `IncomeCard.jsx`, `ExpenseCard.jsx`, `SavingsCard.jsx`, `IncomeVsExpenseChart.jsx`, `ExpenseCategoryChart.jsx`.

---

## 2. Existing Features Reusable in FinSage AI

1. **Authentication & Legacy Password Compatibility (`backend/app/models/models.py`):**
   - `User` model supports both `pbkdf2:sha256` (Werkzeug) and legacy `scrypt:<n>:<r>:<p>$<salt>$<hash>` verification. Must be preserved verbatim so existing user credentials continue working.
   - Admin role flag (`is_admin`) and admin user management endpoints.
2. **Core Transaction Management:**
   - Income/expense CRUD, pagination, sorting by date desc, and CSV export (`report_routes.py`).
3. **Dashboard Summary & 6-Month Aggregation:**
   - Monthly summary, cumulative all-time balance, savings rate, and 6-month income/expense series.
4. **Trained Overspending Risk Classifier (`backend/ML_Models/overspending_risk_model.pkl`):**
   - Trained `RandomForestClassifier` on `expenses_income_summary.csv` (1,155 rows) with `model_features.pkl` (`total_income`, `total_expense`, `expense_ratio`, `savings_rate`, `food_pct`, `shopping_pct`).
5. **Groq LLM Integration (`backend/app/chatbot_service.py`):**
   - Existing `GROQ_API_KEY` and `GROQ_MODEL` (`llama-3.3-70b-versatile`) environment configuration and graceful fallback handling.
6. **INR Formatting Utility (`frontend/src/utils/currency.js`):**
   - `en-IN` Intl currency formatting (`₹`).

---

## 3. Existing Database State & Migration Risks

Inspection on 2026-12-02 revealed a **split-database state**:
- **SQLite (`backend/instance/mywelthai.db`):** Contains **24 users** (including `demo@example.com`, `pawar12@gmail.com` [admin], `sumit8669@gmail.com`, `karan@gmail.com`, plus pytest-created test accounts) and **80 transactions** (`2025-11-01` to `2026-09-29`).
- **PostgreSQL (`DATABASE_URL` in `backend/.env`):** Contains **2 users** (`sumit@gmail.com` id=1 [admin], `nitin@gmail.com` id=2) and **3 transactions** (`2026-10-30`).
- **Zero email overlap** between SQLite and PostgreSQL.

### Identified Migration Risks
1. **Primary Key Collision:** Both SQLite and PostgreSQL start at `id=1`. Merging SQLite records into PostgreSQL requires remapping `user_id` foreign keys and advancing PostgreSQL `SERIAL` sequences (`setval`) after import.
2. **Monetary Precision:** Existing `Transaction.amount` uses IEEE-754 `Float`. Migrating to `Numeric(12, 2)` (`DECIMAL`) prevents floating-point rounding drift.
3. **No Alembic History:** Existing PostgreSQL tables (`users`, `transactions`) were created via `db.create_all()`. Initial Alembic migration must handle both fresh databases and stamping/upgrading existing tables safely without dropping data.
4. **Backup Created:** Pre-transformation backups are saved at `backups/pre_finsage/mywelthai.db.bak`, `backups/pre_finsage/pg_backup.json`, and `backups/pre_finsage/ML_Models/`.

---

## 4. Technical Issues & Bugs in Existing Codebase

1. **Security & Configuration:**
   - Hardcoded fallback `SECRET_KEY = 'dev-secret-key-change-in-production'` duplicated across 7 route files.
   - No centralized dependency injection, no Pydantic schema validation, no rate limiting, no password-change or account-deletion endpoints.
   - Open CORS (`origins: "*"`).
2. **ML & Data Integrity Bugs:**
   - `ml_service.py` filters transactions by `Transaction.created_at >= start_date` instead of `Transaction.date`, causing backdated transactions to be miscounted or ignored.
   - `ml_service.py:predict_overspending_risk` accesses `model.predict_proba(X_scaled)[0][1]` for a 3-class model (`classes_ = [0, 1, 2]`), extracting only probability of class `1` (medium risk) instead of expected risk across classes `[0, 1, 2]`, and falls back to an arbitrary hardcoded formula if loading fails.
   - `ml_service.py:predict_monthly_spending` fits a tiny `RandomForestRegressor(n_estimators=10)` on `[0..N-1]` per HTTP request rather than using a trained, persisted model.
   - `backend/models/` (synthetic-data models from `ml_model_trainer.py`) were deleted in working tree and didn't match `MLService.APP_MODELS_DIR` (`backend/app/models`) anyway.
   - `AIAdvice.jsx` displays hardcoded static `adviceItems` (including `"$150/month"` in USD) instead of dynamic backend recommendations.
3. **Frontend Bugs & Gaps:**
   - `Chat.jsx` calls `http://localhost:5000/api/dashboard/profile` (non-existent endpoint; returns 404) and bypasses `apiClient`.
   - `Sidebar.jsx` Logout button has no click handler.
   - Frontend uses plain JS/JSX without TypeScript, lacks dark mode, Recharts, Lucide React, Framer Motion, and lacks 11 required FinSage AI modules (Health Score, Budgets, Goals, Categorizer, Receipt OCR, Subscriptions, Anomaly Details, Forecasting Charts, RAG Chat, SIP/Investment Learning, Voice Assistant, Reports PDF, Settings).
   - `backend/test_app.py` runs directly against the live configured DB, polluting production tables with `fresh_*@test.com` accounts.

---

## 5. Missing Features (Required for FinSage AI)

- FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic + Uvicorn backend.
- Centralized ML Model Manager (`ModelManager`) with startup loading, versioning, prediction metadata storage, and `/api/v1/ml/model-status`.
- 11 AI/ML & Fintech Modules:
  1. AI Financial Health Score (trained ML model + history + explainability)
  2. Smart Budget Planner (monthly/weekly/category budgets + ML overspending risk & forecast)
  3. Financial Goal Planner (target tracking, math savings rate, ML-assisted completion forecast)
  4. Automatic Expense Categorization (trained NLP TF-IDF + classifier on real descriptions + feedback loop)
  5. Smart Receipt Scanner (OpenCV preprocessing + OCR + ML categorization + confirmation workflow)
  6. Recurring Payment & Subscription Detection (periodicity/amount clustering + price-change & upcoming alerts)
  7. Advanced Anomaly Detection (trained Isolation Forest + behavioral/duplicate/category checks + severity)
  8. Advanced Spending Forecasting (time-aware trained regression/forecasting model + category breakdown)
  9. RAG-Powered AI Financial Assistant (Groq + LangChain + FAISS user-scoped retrieval + chat history)
  10. Investment & SIP Learning Module (SIP, Compound Interest, Lump-Sum, Goal calculators + education)
  11. Voice-Enabled Financial Assistant (Whisper STT + editable transcript + TTS playback)
- Complete React + TypeScript + Tailwind + Recharts + Lucide + Framer Motion UI/UX redesign (13 pages, light/dark mode, FinSage AI branding).
- Docker & Docker Compose deployment setup.
