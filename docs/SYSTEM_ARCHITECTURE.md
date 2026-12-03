# FinSage AI — System Architecture

**FinSage AI – Intelligent Personal Finance & Wealth Management Platform**  
*Smarter Money. Better Decisions.*

---

## 1. High-Level Architecture

```
+-------------------------------------------------------------------+
|               Frontend (React 18 + TypeScript + Vite)             |
|  Tailwind CSS | Lucide Icons | Recharts | Framer Motion | Dark/Light|
|  13 Pages: Landing, Auth, Dashboard, Transactions, Health,        |
|  Budgets, Goals, AI Insights, Subscriptions, Assistant(+Voice),   |
|  Investments, Reports, Profile/Settings, Admin                    |
+---------------------------------+---------------------------------+
                                  | HTTPS / REST JSON + Multipart + Blob
                                  v
+-------------------------------------------------------------------+
|              Backend API (FastAPI + Uvicorn + Pydantic v2)        |
|  JWT Auth (Bearer) | Rate Limiter | CORS | Centralized Exceptions |
|  /api/v1/* (Versioned REST) + Legacy /api/* Compatibility Layer   |
+------+------------------+-------------------+---------------------+
       |                  |                   |
       v                  v                   v
+--------------+  +---------------+  +------------------------------+
| PostgreSQL   |  | ML Model Mgr  |  | AI / OCR / Voice Services    |
| SQLAlchemy 2 |  | Startup Cache |  | - LangChain + Groq LLaMA 3.3 |
| Alembic      |  | Versioning    |  | - FAISS User Vector Retrieval|
| Numeric(12,2)|  | Health API    |  | - OpenCV + OCR Receipt Parser|
| 14 Tables    |  | Pred Logging  |  | - Whisper STT + TTS          |
+--------------+  +---------------+  +------------------------------+
```

---

## 2. Backend Module Layout (`backend/app/`)

```
backend/
  app/
    main.py                     # FastAPI app, lifespan model loading, middleware, routers
    core/
      config.py                 # Pydantic BaseSettings (env-driven, no unsafe prod defaults)
      security.py               # JWT creation/decoding, pbkdf2 & legacy scrypt verification
      dependencies.py           # get_db, get_current_user, require_admin
      exceptions.py             # Standardized JSON error handlers
      rate_limit.py             # In-memory sliding-window / token-bucket rate limiter
      logging.py                # Structured logging (redacts secrets/PII)
    database/
      connection.py             # SQLAlchemy Engine & SessionLocal (PostgreSQL + SQLite test)
      base.py                   # DeclarativeBase
    models/                     # SQLAlchemy 2.0 ORM models (14 entities)
    schemas/                    # Pydantic v2 request/response schemas
    routers/                    # Versioned /api/v1/* FastAPI routers
      auth.py
      transactions.py
      dashboard.py
      analytics.py
      budgets.py
      goals.py
      financial_health.py
      predictions.py            # /api/v1/ml/*
      categorization.py
      receipts.py
      subscriptions.py
      chatbot.py                # /api/v1/chat + voice transcription
      reports.py
      notifications.py
      investments.py
      admin.py
      legacy.py                 # Optional /api/* aliases preserving compatibility
    services/                   # Business & mathematical financial services
    ml/
      model_loader.py           # Centralized MLModelManager (singleton, health, metadata)
      preprocessing.py          # Feature engineering & validation
      prediction_service.py     # Overspending risk (reused .pkl) & prediction logging
      categorization_service.py # NLP expense categorizer + feedback persistence
      anomaly_service.py        # IsolationForest + duplicate/frequency/category anomalies
      forecasting_service.py    # Weekly/monthly/category forecasting
      health_score_service.py   # ML Financial Health Score + explainability
      subscription_service.py   # Recurring payment & subscription detector
    chatbot/
      rag_service.py            # LangChain + FAISS per-user retrieval + Groq LLM
      voice_service.py          # Whisper STT + TTS audio generation
    ocr/
      receipt_scanner.py        # OpenCV preprocessing + Tesseract/EasyOCR + parser
    utils/
      pdf_export.py             # ReportLab/FPDF2 branded FinSage AI PDF reports
  alembic/                      # Versioned PostgreSQL migrations
  ml_pipelines/                 # Reproducible training & evaluation scripts
  tests/                        # Isolated Pytest suite (never touches live DB)
```

---

## 3. Database Schema (14 Entities, PostgreSQL + Alembic)

1. `users` — Existing table preserved (`id`, `email`, `password_hash`, `first_name`, `last_name`, `phone`, `is_admin`, `created_at`, `updated_at`)
2. `transactions` — Existing table preserved & upgraded (`amount` -> `Numeric(12, 2)`, added `merchant`, `is_recurring`, `category_confidence`, `receipt_id`, `updated_at`)
3. `budgets` — Monthly/weekly/category budgets per user
4. `financial_goals` — Personal goals (`target_amount`, `current_amount`, `target_date`, `status`, `category`)
5. `goal_contributions` — Goal deposit/progress history
6. `financial_health_history` — Timestamped ML health scores & factor breakdowns
7. `ml_model_metadata` — Model name, version, algorithm, artifact path, metrics JSON, status
8. `ml_prediction_logs` — Audit trail of predictions (user_id, model_name, version, summary output, latency, created_at)
9. `anomaly_alerts` — Persisted anomalies, severity, score, explanation, acknowledged/dismissed status
10. `recurring_payments` — Detected/confirmed subscriptions, cadence, average amount, next expected date, price-change flag
11. `receipts` — Uploaded receipt metadata, image hash (deduplication), raw OCR text, parsed JSON, confirmation status
12. `chat_conversations` — Per-user chat sessions
13. `chat_messages` — Persistent user & assistant messages with cited data context
14. `notifications` — Overspending alerts, upcoming subscriptions, goal milestones, anomaly alerts
15. `user_preferences` — Theme (`light`/`dark`), currency, monthly budget alerts, notification toggles, categorization feedback count
16. `categorization_feedback` — User-corrected transaction description -> true category labels for retraining

---

## 4. Security & Privacy Controls

- **User Isolation:** Every query on transactions, budgets, goals, receipts, anomalies, subscriptions, notifications, and FAISS vector indices is strictly scoped by `user_id == current_user.id`.
- **Authentication:** HS256 JWT with configurable expiration; `SECRET_KEY` required in non-test environments (no static production fallback).
- **Password Verification:** Preserves Werkzeug `pbkdf2:sha256` and legacy `scrypt` verification; new passwords hashed with `pbkdf2:sha256`.
- **Upload Safety:** Receipt images and voice audio validated by extension, MIME type, and max file size (e.g., 10 MB), stored outside public static serving with SHA-256 hash deduplication.
- **No Sensitive Logging:** Logs omit passwords, JWTs, API keys, and raw transaction details.
