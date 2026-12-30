"""Centralized environment-based configuration for Incursion."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Incursion Grievance Platform"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Database (PostgreSQL 19 via psycopg 3)
    database_url: SecretStr | None = Field(
        default=None,
        description="SQLAlchemy PostgreSQL connection URL. Never expose in logs or responses.",
    )
    test_database_url: SecretStr | None = Field(
        default=None,
        description="Dedicated test database URL (incursion_test). Never points to incursion_dev.",
    )
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    db_echo: bool = False

    # Authentication
    jwt_secret_key: SecretStr = Field(
        default=SecretStr("INSECURE_DEV_PLACEHOLDER_REPLACE_VIA_ENV"),
        description="JWT signing secret. Must be overridden in non-test environments.",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)

    # Evidence Storage
    evidence_storage_backend: Literal["local", "object"] = "local"
    evidence_storage_path: Path = Path("./storage/evidence")
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    allowed_upload_types: str = "application/pdf,image/jpeg,image/png"

    # CORS
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000,null"

    @field_validator("database_url", "test_database_url", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: str | SecretStr | None) -> str | SecretStr | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def allowed_mime_types(self) -> tuple[str, ...]:
        """Return normalized tuple of permitted evidence MIME types."""
        return tuple(
            item.strip().lower()
            for item in self.allowed_upload_types.split(",")
            if item.strip()
        )

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
