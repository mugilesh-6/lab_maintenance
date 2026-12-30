from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "LabPulse"
    APP_ENV: str = "development"
    DEBUG: bool = False
    PUBLIC_APP_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"

    # PostgreSQL 16 ONLY (never SQLite/MongoDB)
    DATABASE_URL: str = "postgresql+psycopg://labpulse_user:labpulse_dev_pass_2026@db:5432/labpulse_db"

    # Security / JWT
    JWT_SECRET_KEY: str = "labpulse-change-this-secret-key-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    RESET_TOKEN_EXPIRE_MINUTES: int = 30

    # Initial Admin Bootstrap
    INITIAL_ADMIN_NAME: str = "Dr. Evelyn Harper"
    INITIAL_ADMIN_EMAIL: str = "admin@labpulse.edu"
    INITIAL_ADMIN_PASSWORD: str = "ChangeMe@Admin123"
    INITIAL_ADMIN_PHONE: str = "+15550001000"
    SEED_DEMO_DATA: bool = True

    # Files & Static SPA
    UPLOAD_DIR: str = str(Path(__file__).resolve().parents[3] / "uploads")
    FRONTEND_DIST_DIR: str = str(Path(__file__).resolve().parents[3] / "frontend" / "dist")
    MAX_UPLOAD_SIZE_MB: int = 5

    # Smart Escalation SLAs (hours)
    SLA_LOW_HOURS: int = 72
    SLA_MEDIUM_HOURS: int = 36
    SLA_HIGH_HOURS: int = 12
    SLA_CRITICAL_HOURS: int = 4

    # Reservations
    RESERVATION_MAX_DURATION_HOURS: int = 4
    RESERVATION_MIN_CANCEL_MINUTES: int = 15

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
