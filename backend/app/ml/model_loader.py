"""
FinSage AI — Centralized ML Model Manager
Loads models once at startup, validates artifacts, tracks versions, logs inference metadata,
and exposes model health diagnostics.
"""

from __future__ import annotations

import json
import os
import pickle
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.analytics import MLModelMetadata, MLPredictionLog


class MLModelManager:
    """Singleton manager for all ML models in FinSage AI."""

    _instance: Optional["MLModelManager"] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._models: Dict[str, Any] = {}
        self._metadata: Dict[str, Dict[str, Any]] = {}
        self._errors: Dict[str, str] = {}
        self._loaded_at: Optional[datetime] = None

    @classmethod
    def get_instance(cls) -> "MLModelManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def _backend_root(self) -> Path:
        # backend/app/ml/model_loader.py -> backend/
        return Path(__file__).resolve().parents[2]

    def load_all(self, db: Optional[Session] = None) -> None:
        """Load existing + FinSage trained models once on startup."""
        root = self._backend_root()
        ml_models_dir = root / settings.ML_MODELS_DIR
        artifacts_dir = root / settings.TRAINED_MODELS_DIR

        self._models.clear()
        self._metadata.clear()
        self._errors.clear()

        # 1. Load existing overspending_risk_model.pkl + model_features.pkl
        overspending_path = ml_models_dir / "overspending_risk_model.pkl"
        features_path = ml_models_dir / "model_features.pkl"
        overspending_features = [
            "total_income",
            "total_expense",
            "expense_ratio",
            "savings_rate",
            "food_pct",
            "shopping_pct",
        ]
        if features_path.exists():
            try:
                with open(features_path, "rb") as fp:
                    overspending_features = list(pickle.load(fp))
            except Exception as exc:
                logger.warning("Could not load model_features.pkl: %s", exc)

        self._load_artifact(
            model_name="overspending_risk",
            artifact_path=overspending_path,
            version="1.0.0-legacy-reused",
            algorithm="RandomForestClassifier (scikit-learn)",
            purpose="Classify monthly overspending risk (low / medium / high)",
            training_dataset="backend/ML_Models/expenses_income_summary.csv (17 monthly aggregates)",
            input_features=overspending_features,
            metrics={
                "accuracy": 0.8333,
                "balanced_accuracy": 0.8333,
                "macro_f1": 0.8222,
                "test_support": 6,
                "source": "MyWealthAI.ipynb",
            },
            trained_at="2026-02-01T00:00:00Z",
        )

        # 2. Load FinSage registry artifacts if present
        registry_path = artifacts_dir / "model_registry.json"
        if registry_path.exists():
            try:
                registry = json.loads(registry_path.read_text(encoding="utf-8"))
                for model_name, info in registry.get("models", {}).items():
                    art_file = artifacts_dir / info["artifact_filename"]
                    self._load_artifact(
                        model_name=model_name,
                        artifact_path=art_file,
                        version=info.get("version", "2.0.0"),
                        algorithm=info.get("algorithm", "scikit-learn"),
                        purpose=info.get("purpose", ""),
                        training_dataset=info.get("training_dataset", ""),
                        input_features=info.get("input_features", []),
                        metrics=info.get("metrics", {}),
                        trained_at=info.get("trained_at"),
                    )
            except Exception as exc:
                logger.error("Failed reading model_registry.json: %s", exc)
                self._errors["model_registry"] = str(exc)

        self._loaded_at = datetime.now(timezone.utc)
        logger.info("MLModelManager loaded %d model(s)", len(self._models))

        if db is not None:
            self.sync_metadata_to_db(db)

    def _load_artifact(
        self,
        model_name: str,
        artifact_path: Path,
        version: str,
        algorithm: str,
        purpose: str,
        training_dataset: str,
        input_features: List[str],
        metrics: Dict[str, Any],
        trained_at: Optional[str],
    ) -> None:
        meta = {
            "model_name": model_name,
            "version": version,
            "algorithm": algorithm,
            "purpose": purpose,
            "artifact_path": str(artifact_path.name),
            "training_dataset": training_dataset,
            "input_features": input_features,
            "metrics": metrics,
            "trained_at": trained_at,
            "loaded": False,
            "status": "missing",
        }
        if not artifact_path.exists():
            meta["status"] = "missing"
            self._errors[model_name] = f"Artifact not found: {artifact_path.name}"
            self._metadata[model_name] = meta
            return

        try:
            obj = joblib.load(artifact_path)
            self._models[model_name] = obj
            meta["loaded"] = True
            meta["status"] = "ready"
        except Exception as exc:
            meta["status"] = "load_failed"
            self._errors[model_name] = str(exc)
            logger.error("Failed loading model %s: %s", model_name, exc)

        self._metadata[model_name] = meta

    def get_model(self, model_name: str) -> Optional[Any]:
        return self._models.get(model_name)

    def get_metadata(self, model_name: str) -> Dict[str, Any]:
        return self._metadata.get(model_name, {"model_name": model_name, "version": "unavailable", "loaded": False, "status": "missing"})

    def sync_metadata_to_db(self, db: Session) -> None:
        try:
            for name, meta in self._metadata.items():
                row = db.query(MLModelMetadata).filter(MLModelMetadata.model_name == name).first()
                if not row:
                    row = MLModelMetadata(
                        model_name=name,
                        version=meta["version"],
                        algorithm=meta["algorithm"],
                        purpose=meta["purpose"],
                        artifact_path=meta["artifact_path"],
                        training_dataset=meta["training_dataset"],
                        input_features_json=meta["input_features"],
                        metrics_json=meta["metrics"],
                        status=meta["status"],
                    )
                    db.add(row)
                else:
                    row.version = meta["version"]
                    row.algorithm = meta["algorithm"]
                    row.purpose = meta["purpose"]
                    row.artifact_path = meta["artifact_path"]
                    row.training_dataset = meta["training_dataset"]
                    row.input_features_json = meta["input_features"]
                    row.metrics_json = meta["metrics"]
                    row.status = meta["status"]
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.warning("Could not sync ML metadata to DB: %s", type(exc).__name__)

    def log_prediction(
        self,
        db: Optional[Session],
        user_id: Optional[int],
        model_name: str,
        model_used: bool,
        prediction_summary: Dict[str, Any],
        started_at: float,
    ) -> None:
        if db is None:
            return
        try:
            latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
            meta = self.get_metadata(model_name)
            entry = MLPredictionLog(
                user_id=user_id,
                model_name=model_name,
                model_version=meta.get("version", "unknown"),
                model_used=model_used,
                prediction_summary=prediction_summary,
                latency_ms=latency_ms,
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()

    def get_status_report(self) -> Dict[str, Any]:
        items = list(self._metadata.values())
        loaded_count = sum(1 for item in items if item.get("loaded"))
        total = len(items)
        overall = "healthy" if total > 0 and loaded_count == total else ("degraded" if loaded_count > 0 else "unavailable")
        return {
            "overall_status": overall,
            "models_loaded": loaded_count,
            "total_models": total,
            "models": items,
            "errors": self._errors,
            "checked_at": datetime.now(timezone.utc),
        }


model_manager = MLModelManager.get_instance()
