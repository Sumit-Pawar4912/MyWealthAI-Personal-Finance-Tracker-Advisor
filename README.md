# FinSage AI – Intelligent Personal Finance & Wealth Management Platform

> **Smarter Money. Better Decisions.**

FinSage AI is a full-stack, AI/ML-powered personal finance management platform built with **React 18 + TypeScript + Tailwind CSS + Recharts**, **FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL**, **Scikit-learn**, **LangChain + Groq + FAISS**, **OpenCV + OCR**, and **Whisper Voice**.

---

## Core Capabilities

- **AI Financial Health Score (0–100):** Trained `GradientBoostingRegressor` with explainable behavioral factor attribution and historical tracking.
- **Smart Budget Planner:** Monthly & weekly category budgets with actual vs. planned utilization and ML spending forecasts.
- **Financial Goal Planner:** Personal milestones with deterministic required monthly savings and ML-assisted completion projections.
- **Automatic Expense Categorization:** Trained TF-IDF + Balanced `LogisticRegression` classifier across 8 categories with user-correction feedback logging.
- **Smart Receipt Scanner (OCR):** OpenCV image preprocessing + Tesseract OCR + ML category prediction with user confirmation and duplicate-hash protection.
- **Recurring Payment & Subscription Detection:** Temporal & amount clustering for weekly/monthly/quarterly/annual subscriptions, price-change alerts, and upcoming renewal reminders.
- **Advanced Anomaly Detection:** `IsolationForest` + category z-score + duplicate candidate + frequency spike detection.
- **Spending Forecasting:** Time-aware `GradientBoostingRegressor` with lag/calendar features, uncertainty bands, and category breakdowns.
- **RAG-Powered AI Financial Assistant:** LangChain + Groq (`llama-3.3-70b-versatile`) + user-isolated FAISS vector retrieval over verified financial data.
- **Voice-Enabled Assistant:** Groq Whisper speech-to-text + editable transcript + TTS playback.
- **Investment & SIP Learning:** SIP, Lump-Sum, Compound Interest, and Goal SIP calculators with educational guides (illustrative estimates).
- **Reports & Exports:** Monthly, annual, and category-wise summaries with CSV and FinSage AI branded PDF exports.

---

## Architecture & Documentation

- [Project Audit](docs/PROJECT_AUDIT.md)
- [Existing & Target ML Models](docs/EXISTING_ML_MODELS.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)

---

## Local Setup

### 1. Backend (FastAPI + PostgreSQL)

```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt

# Configure .env (copy from .env.example)
alembic upgrade head

# Train / refresh ML artifacts
python ml_pipelines/train_all.py

# Start Uvicorn server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs are available at `http://localhost:8000/docs` (Swagger UI) and `http://localhost:8000/redoc` (ReDoc).

### 2. Frontend (React + TypeScript + Vite)

```bash
cd frontend
npm install
npm run dev
```

### 3. Docker Compose

```bash
docker compose up --build
```

---

## Testing

```bash
# Backend isolated pytest suite
cd backend
pytest tests/test_finsage_api.py -v

# Frontend TypeScript check & production build
cd frontend
npx tsc --noEmit
npm run build
```
