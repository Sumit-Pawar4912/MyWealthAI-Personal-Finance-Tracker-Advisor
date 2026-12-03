"""
FinSage AI — FastAPI Application Entrypoint
Intelligent Personal Finance & Wealth Management Platform
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.core.rate_limit import RateLimitMiddleware
from app.database.connection import SessionLocal
from app.ml.model_loader import model_manager
from app.routers import (
    admin,
    analytics,
    auth,
    budgets,
    chatbot,
    dashboard,
    financial_health,
    goals,
    investments,
    notifications,
    predictions,
    receipts,
    reports,
    subscriptions,
    transactions,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.ENVIRONMENT)
    db = SessionLocal()
    try:
        model_manager.load_all(db=db)
    finally:
        db.close()
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_FULL_NAME,
    description=f"{settings.APP_TAGLINE} — Versioned REST API for personal finance, ML predictions, OCR receipts, and RAG assistant.",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
register_exception_handlers(app)

# Versioned /api/v1/* Routers
for router_module in (
    auth,
    transactions,
    dashboard,
    analytics,
    budgets,
    goals,
    financial_health,
    predictions,
    receipts,
    subscriptions,
    chatbot,
    reports,
    notifications,
    investments,
    admin,
):
    app.include_router(router_module.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "app": settings.APP_NAME,
        "full_name": settings.APP_FULL_NAME,
        "tagline": settings.APP_TAGLINE,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/api/v1/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    model_status = model_manager.get_status_report()
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ml_models_loaded": model_status["models_loaded"],
        "ml_total_models": model_status["total_models"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
