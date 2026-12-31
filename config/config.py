"""Application configuration for Close the Loop backend."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATABASE_DIR = BASE_DIR / "database"
UPLOAD_DIR = BASE_DIR / "uploads"

DATABASE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class Settings:
    APP_NAME: str = "Close the Loop — Grievance Redressal API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = os.getenv("CTL_DEBUG", "true").lower() == "true"

    # Database (SQLite locally; set CTL_DATABASE_URL for PostgreSQL in prod)
    DATABASE_URL: str = os.getenv(
        "CTL_DATABASE_URL",
        f"sqlite:///{(DATABASE_DIR / 'close_the_loop.db').as_posix()}",
    )

    # Security / Auth
    SECRET_KEY: str = os.getenv("CTL_SECRET_KEY", "dev-change-me-in-production-secret-key")
    AUDIT_HMAC_SECRET: str = os.getenv("CTL_AUDIT_HMAC_SECRET", "dev-audit-hmac-secret-change-in-prod")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("CTL_TOKEN_EXPIRE_MINUTES", "60"))
    OTP_EXPIRE_MINUTES: int = int(os.getenv("CTL_OTP_EXPIRE_MINUTES", "10"))

    # Google Gemini AI & Embeddings (never exposed to frontend)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    DUPLICATE_SIMILARITY_THRESHOLD: float = float(os.getenv("CTL_DUPLICATE_THRESHOLD", "0.85"))

    # OpenStreetMap Nominatim location intelligence
    OSM_NOMINATIM_URL: str = os.getenv("OSM_NOMINATIM_URL", "https://nominatim.openstreetmap.org")
    OSM_USER_AGENT: str = os.getenv("OSM_USER_AGENT", "CloseTheLoopCivicPortal/1.0")
    OSM_TIMEOUT_SECONDS: float = float(os.getenv("OSM_TIMEOUT_SECONDS", "6"))

    # File uploads (evidence & Yes/No resolution photos)
    UPLOAD_DIR: Path = UPLOAD_DIR
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("CTL_MAX_UPLOAD_SIZE_MB", "10"))
    ALLOWED_IMAGE_EXTENSIONS: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp")

    # Default SLA thresholds (hours)
    DEFAULT_SLA_HOURS: dict[str, int] = {
        "water": 24,
        "road": 72,
        "garbage": 12,
        "streetlight": 24,
        "drainage": 36,
        "electricity": 12,
        "other": 48,
    }

    # CORS origins for local HTML frontend
    CORS_ORIGINS: List[str] = [
        o.strip()
        for o in os.getenv(
            "CTL_CORS_ORIGINS",
            "http://localhost:5500,http://127.0.0.1:5500,http://localhost:8000,http://127.0.0.1:8000,null",
        ).split(",")
        if o.strip()
    ]


settings = Settings()
