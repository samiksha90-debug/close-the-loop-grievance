"""Tests for evidence SHA-256 hashing and duplicate/signature checks."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.evidence.verification import compute_sha256, verify_evidence_metadata
from database.database import Base
from database.models import Grievance, GrievanceEvidence, User


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_evidence_signature_and_duplicate_detection():
    db = _make_session()
    try:
        citizen = User(full_name="Cit", email="c@test.com", password_hash="x", role="citizen")
        db.add(citizen)
        db.flush()

        g1 = Grievance(tracking_id="CLT-1", title="T1", description="D1", category="road", citizen_id=citizen.id)
        g2 = Grievance(tracking_id="CLT-2", title="T2", description="D2", category="road", citizen_id=citizen.id)
        db.add_all([g1, g2])
        db.flush()

        fake_jpeg = b"\xff\xd8\xff\xe0" + b"0" * 1500
        h = compute_sha256(fake_jpeg)

        first = verify_evidence_metadata(fake_jpeg, "citizen_yes", db, g1.id, h)
        assert first["verified"] is True

        db.add(
            GrievanceEvidence(
                grievance_id=g1.id,
                uploaded_by_user_id=citizen.id,
                evidence_type="citizen_yes",
                file_name="a.jpg",
                file_path="/uploads/grievance_1/a.jpg",
                sha256_hash=h,
            )
        )
        db.commit()

        dup = verify_evidence_metadata(fake_jpeg, "citizen_no", db, g2.id, h)
        assert dup["verified"] is False
        assert "Duplicate" in dup["notes"]
    finally:
        db.close()
