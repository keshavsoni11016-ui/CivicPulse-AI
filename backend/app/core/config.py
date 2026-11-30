"""Application configuration via environment variables with safe local defaults."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CivicPulse AI (Nivaran Intelligence)"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Database: PostgreSQL primary, SQLite local fallback
    DATABASE_URL: str = "postgresql+psycopg2://civicpulse:change_me@localhost:5432/civicpulse_db"
    SQLITE_FALLBACK_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'civicpulse_local.db').as_posix()}"
    ALLOW_SQLITE_FALLBACK: bool = True

    # Security
    SECRET_KEY: str = "dev-only-change-this-secret-key-before-deployment"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Demo seeded credentials (override via environment variables in production)
    DEMO_ADMIN_USERNAME: str = "admin@civicpulse.local"
    DEMO_ADMIN_PASSWORD: str = "CivicPulse#Demo2026"
    DEMO_OFFICER_USERNAME: str = "officer@civicpulse.local"
    DEMO_OFFICER_PASSWORD: str = "Officer#Demo2026"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # AI Engine configurable multi-signal weights (documented starting design)
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    ENABLE_LOCAL_EMBEDDING_CACHE: bool = True
    WEIGHT_SEMANTIC: float = 0.40
    WEIGHT_GEO: float = 0.25
    WEIGHT_TEMPORAL: float = 0.15
    WEIGHT_CROSS_DEPT: float = 0.20

    # Dataset locations
    COMPLAINTS_CSV_PATH: str = str(ROOT_DIR / "output" / "complaints.csv")
    GROUND_TRUTH_CSV_PATH: str = str(ROOT_DIR / "output" / "ground_truth.csv")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
