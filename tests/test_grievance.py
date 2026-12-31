"""Tests for grievance registration and citizen Yes/No workflow."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.audit.audit_log import verify_chain
from backend.grievance.registration import register_grievance
from backend.grievance.workflow import record_citizen_confirmation, transition_status
from database.database import Base
from database.models import Department, SLASetting, User


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_grievance_lifecycle_and_citizen_confirmation():
    db = _make_session()
    try:
        pwd = Department(code="pwd", name="Public Works Department")
        db.add(pwd)
        db.add(SLASetting(category="road", resolution_hours=48, escalation_hours=60, auto_escalate=True))
        db.flush()

        citizen = User(full_name="Citizen", email="c@example.com", password_hash="x", role="citizen")
        officer = User(
            full_name="Officer R. Mehta",
            email="o@example.com",
            password_hash="x",
            role="officer",
            department_id=pwd.id,
        )
        db.add_all([citizen, officer])
        db.commit()

        g = register_grievance(
            db=db,
            citizen=citizen,
            title="Pothole on Main St",
            description="Deep pothole near bus stop",
            category="road",
            location_text="Main St, Ward 4",
        )
        assert g.assigned_officer_id == officer.id
        assert g.status == "assigned"

        transition_status(db, g, "in_progress", officer, note="Crew dispatched")
        transition_status(db, g, "resolved", officer, note="Patched and leveled")
        assert g.status == "resolved"

        # Citizen selects No -> reopened
        record_citizen_confirmation(db, g, citizen, resolved=False, feedback="Still bumpy")
        assert g.status == "reopened"

        # Officer resolves again -> citizen selects Yes -> closed
        transition_status(db, g, "resolved", officer, note="Re-leveled properly")
        record_citizen_confirmation(db, g, citizen, resolved=True, feedback="Looks great")
        assert g.status == "closed"

        # Entire lifecycle must produce a valid audit hash chain
        chain = verify_chain(db)
        assert chain["valid"] is True
        assert chain["total_blocks"] == 6
    finally:
        db.close()
