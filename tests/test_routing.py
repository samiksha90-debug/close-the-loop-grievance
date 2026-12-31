"""Tests for ward normalization and grievance auto-routing."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.routing.location_resolver import normalize_ward, resolve_zone
from backend.routing.routing_engine import assign_officer, resolve_department
from database.database import Base
from database.models import Department, Grievance, User


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_normalize_ward_and_zone():
    assert normalize_ward("", "Near Main Road, ward 12") == "Ward 12"
    assert resolve_zone("Ward 3") == "North Zone"
    assert resolve_zone("Ward 12") == "South Zone"


def test_routing_picks_least_loaded_officer():
    db = _make_session()
    try:
        pwd = Department(code="pwd", name="Public Works Department")
        db.add(pwd)
        db.flush()

        citizen = User(full_name="Citizen A", email="cit@test.com", password_hash="x", role="citizen")
        o1 = User(
            full_name="Officer 1",
            email="o1@test.com",
            password_hash="x",
            role="officer",
            department_id=pwd.id,
            ward="Ward 5",
        )
        o2 = User(
            full_name="Officer 2",
            email="o2@test.com",
            password_hash="x",
            role="officer",
            department_id=pwd.id,
            ward="Ward 5",
        )
        db.add_all([citizen, o1, o2])
        db.flush()

        # Give Officer 1 an active grievance
        db.add(
            Grievance(
                tracking_id="CLT-2026-1001",
                title="Pothole",
                description="Big pothole",
                category="road",
                status="assigned",
                citizen_id=citizen.id,
                department_id=pwd.id,
                assigned_officer_id=o1.id,
            )
        )
        db.commit()

        dept = resolve_department(db, "road")
        assert dept is not None and dept.code == "pwd"

        chosen = assign_officer(db, pwd.id, "Ward 5")
        assert chosen is not None and chosen.id == o2.id
    finally:
        db.close()
