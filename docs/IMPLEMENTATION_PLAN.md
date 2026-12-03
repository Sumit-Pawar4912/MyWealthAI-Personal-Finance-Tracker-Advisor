# FinSage AI — Phased Implementation Plan

## Phase 1: Project Audit & Backup (Complete)
- Inspect existing Flask backend, React frontend, SQLite (`mywelthai.db`), PostgreSQL (`DATABASE_URL`), and ML artifacts (`backend/ML_Models/`).
- Create backup of SQLite DB, PostgreSQL rows, and ML models in `backups/pre_finsage/`.
- Produce `PROJECT_AUDIT.md`, `EXISTING_ML_MODELS.md`, `SYSTEM_ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`.

## Phase 2: Backend Migration (Flask -> FastAPI + PostgreSQL + Alembic)
1. Install FastAPI, Uvicorn, Pydantic v2, pydantic-settings, Alembic, SlowAPI/rate limiting, and supporting libraries in `backend/venv`.
2. Build modular `backend/app/` FastAPI structure (`core/`, `database/`, `models/`, `schemas/`, `routers/`, `services/`).
3. Configure Alembic migrations targeting PostgreSQL with `Numeric(12, 2)` monetary types and all 16 tables.
4. Safely migrate all non-conflicting users and transactions from `backend/instance/mywelthai.db` into PostgreSQL alongside existing PostgreSQL records, preserving password hashes and resetting sequences.
5. Migrate all existing auth, transaction, dashboard, analytics, advice, chatbot, report, and admin endpoints to `/api/v1/*` (with clean OpenAPI/Swagger & ReDoc).

## Phase 3: ML Modernization & Centralized Model Management
1. Build `MLModelManager` (`backend/app/ml/model_loader.py`) loaded via FastAPI lifespan.
2. Integrate and fix existing `overspending_risk_model.pkl` + `model_features.pkl`.
3. Build reproducible training/evaluation scripts (`backend/ml_pipelines/train_all.py`) using `expenses_income_summary.csv` and rigorous train/val/test splits:
   - `expense_categorizer` (TF-IDF + Calibrated LinearSVC/LogisticRegression)
   - `anomaly_detector` (IsolationForest + statistical/duplicate rules)
   - `spending_forecaster` (time-aware GradientBoostingRegressor / Ridge)
   - `financial_health` (GradientBoostingRegressor trained on multi-profile financial health targets)
4. Record honest evaluation metrics into `model_registry.json` and `ml_model_metadata` DB table, plus `GET /api/v1/ml/model-status`.

## Phase 4: Implement All 11 AI/ML & Fintech Features
1. AI Financial Health Score (`/api/v1/financial-health/*`)
2. Smart Budget Planner (`/api/v1/budgets/*`)
3. Financial Goal Planner (`/api/v1/goals/*`)
4. Automatic Expense Categorization + Feedback (`/api/v1/ml/categorize`, `/api/v1/categorization/*`)
5. Smart Receipt Scanner via OpenCV + OCR (`/api/v1/receipts/*`)
6. Recurring Payment & Subscription Detection (`/api/v1/subscriptions/*`)
7. Advanced Anomaly Detection (`/api/v1/ml/anomaly-detection`, `/api/v1/anomalies/*`)
8. Advanced Spending Forecasting (`/api/v1/ml/forecast`)
9. RAG-Powered AI Financial Assistant with Groq + LangChain + FAISS (`/api/v1/chat/*`)
10. Investment & SIP Learning Calculators (`/api/v1/investments/*`)
11. Voice-Enabled Assistant with Whisper STT & TTS (`/api/v1/voice/*` & browser Web Speech fallback if local Whisper unavailable)
12. Reports (Monthly/Annual JSON, CSV, FinSage AI PDF) & Notifications (`/api/v1/reports/*`, `/api/v1/notifications/*`)

## Phase 5: Complete Frontend UI/UX Redesign (FinSage AI)
- Upgrade `frontend/` to TypeScript (`tsconfig.json`, `.tsx`/`.ts`), install `lucide-react`, `recharts`, `framer-motion`.
- Build custom FinSage AI SVG logo, dark/light theme provider, responsive sidebar/topbar shell, and all 13 pages connected to real `/api/v1/*` endpoints.

## Phase 6: Integration & QA Testing
- Isolated Pytest suite covering auth, authorization, user data isolation, transactions, budgets, goals, ML inference, OCR, RAG chatbot, reports, and DB migrations.
- Vitest + TypeScript build verification (`tsc --noEmit`, `vite build`, `vitest run`).
- Live end-to-end API + UI verification.

## Phase 7: Deployment & Final Documentation
- `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `backend/.env.example`, `frontend/.env.example`.
- Update root `README.md` and `docs/` (Database, ML, API, Installation, Deployment) with complete FinSage AI branding.
