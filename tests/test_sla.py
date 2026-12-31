"""Tests for SLA evaluation and automatic escalation."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.sla.escalation import run_sla_escalations
from backend.sla.sla_engine import evaluate_sla
from database.database import Base
from database.models import Grievance, SLASetting, User


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_evaluate_sla_and_escalation():
    db = _make_session()
    try:
        citizen = User(full_name="Cit", email="c@test.com", password_hash="x", role="citizen")
        admin = User(full_name="Adm", email="a@test.com", password_hash="x", role="admin")
        db.add_all([citizen, admin])
        db.add(SLASetting(category="road", resolution_hours=48, escalation_hours=60, auto_escalate=True))
        db.flush()

        overdue = Grievance(
            tracking_id="CLT-2026-2001",
            title="Broken road",
            description="Overdue road issue",
            category="road",
            status="in_progress",
            citizen_id=citizen.id,
            sla_due_at=datetime.now(timezone.utc) - timedelta(hours=5),
        )
        on_track = Grievance(
            tracking_id="CLT-2026-2002",
            title="New road issue",
            description="Within SLA",
            category="road",
            status="assigned",
            citizen_id=citizen.id,
            sla_due_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        db.add_all([overdue, on_track])
        db.commit()

        assert evaluate_sla(overdue)["is_breached"] is True
        assert evaluate_sla(on_track)["status"] == "on_track"

        report = run_sla_escalations(db)
        assert report["escalated_count"] == 1
        assert "CLT-2026-2001" in report["escalated_tracking_ids"]
    finally:
        db.close()
