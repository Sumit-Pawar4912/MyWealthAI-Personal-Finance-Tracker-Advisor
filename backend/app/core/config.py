"""
FinSage AI — Application Configuration
Environment-driven configuration using Pydantic Settings.
"""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "FinSage AI"
    APP_FULL_NAME: str = "FinSage AI – Intelligent Personal Finance & Wealth Management Platform"
    APP_TAGLINE: str = "Smarter Money. Better Decisions."
    APP_VERSION: str = "2.0.0"

    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)

    # Security & JWT
    SECRET_KEY: str = Field(default="")
    JWT_ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60 * 24 * 7)  # 7 days

    # Database
    DATABASE_URL: str = Field(default="sqlite:///instance/mywelthai.db")
    DB_POOL_SIZE: int = Field(default=10)
    DB_MAX_OVERFLOW: int = Field(default=20)

    # CORS
    CORS_ORIGINS: str = Field(
        default="http://localhost:5173,http://localhost:5174,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:5174"
    )

    # Generative AI (Groq)
    GROQ_API_KEY: str = Field(default="")
    GROQ_MODEL: str = Field(default="llama-3.3-70b-versatile")
    GROQ_WHISPER_MODEL: str = Field(default="whisper-large-v3-turbo")

    # Rate limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=120)
    AUTH_RATE_LIMIT_PER_MINUTE: int = Field(default=20)

    # Uploads
    MAX_UPLOAD_SIZE_MB: int = Field(default=10)
    UPLOAD_DIR: str = Field(default="uploads")

    # ML Artifacts
    ML_MODELS_DIR: str = Field(default="ML_Models")
    TRAINED_MODELS_DIR: str = Field(default="app/ml/artifacts")

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not value:
            return "sqlite:///instance/mywelthai.db"
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @field_validator("SECRET_KEY", mode="after")
    @classmethod
    def validate_secret_key(cls, value: str, info) -> str:
        env = (info.data.get("ENVIRONMENT") or os.getenv("ENVIRONMENT") or os.getenv("FLASK_ENV") or "development").lower()
        insecure_values = {"", "dev-secret-key-change-in-production", "changeme", "secret"}
        if env == "production":
            if value in insecure_values or len(value) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a strong random value (>= 32 chars) in production."
                )
            return value
        if not value:
            # Generate an ephemeral secret for non-prod runs where SECRET_KEY wasn't supplied
            return secrets.token_urlsafe(32)
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
