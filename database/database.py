"""Database engine, session factory, and initialization helpers."""

from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config.config import settings


connect_args = (
    {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True,
)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and seed default departments and SLA thresholds."""
    # Import models so metadata is registered before create_all
    from database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Idempotent additive migration for existing SQLite databases
    if settings.DATABASE_URL.startswith("sqlite"):
        with engine.begin() as conn:
            existing_cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(grievances)")).fetchall()
            }
            additions = {
                "ai_summary": "TEXT DEFAULT ''",
                "ai_suggested_category": "VARCHAR(40)",
                "ai_suggested_priority": "VARCHAR(16)",
                "ai_confidence": "FLOAT",
                "duplicate_of_tracking_id": "VARCHAR(32)",
            }
            for col_name, col_def in additions.items():
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE grievances ADD COLUMN {col_name} {col_def}"))

    with SessionLocal() as db:
        default_departments = [
            ("pwd", "Public Works Department", "Roads, potholes, streetlights, and drainage"),
            ("health", "Health Department", "Sanitation, garbage collection, and public health"),
            ("education", "Education Department", "Municipal schools and education facilities"),
            ("water", "Water Supply Department", "Water leakage, pressure, and quality issues"),
            ("electricity", "Electricity Department", "Power outages and electrical safety"),
        ]
        for code, name, description in default_departments:
            exists = db.query(models.Department).filter_by(code=code).first()
            if not exists:
                db.add(models.Department(code=code, name=name, description=description))

        for category, hours in settings.DEFAULT_SLA_HOURS.items():
            exists = db.query(models.SLASetting).filter_by(category=category).first()
            if not exists:
                db.add(
                    models.SLASetting(
                        category=category,
                        resolution_hours=hours,
                        escalation_hours=hours + 12,
                        auto_escalate=True,
                    )
                )

        db.commit()
