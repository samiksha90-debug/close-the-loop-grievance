"""Isolated end-to-end validation covering Citizen, Officer, Admin, OTP, evidence,
audit ledger integrity, cross-role security, expired tokens, and error handling.

Uses a dedicated temporary SQLite database so production data is never polluted.
"""

from __future__ import annotations

import io
import os
import tempfile
from datetime import datetime, timedelta, timezone

import jwt
import pytest

pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.main import app
from backend.security.privacy import hash_password
from config.config import settings
from database.database import Base, get_db
from database.models import AuditLog, Department, SLASetting, User


# Valid minimal JPEG bytes (>1KB so verification marks high confidence)
def _make_jpeg_bytes(seed: bytes = b"A") -> bytes:
    return b"\xff\xd8\xff\xe0" + (seed * 1400)


@pytest.fixture()
def isolated_env():
    fd, db_path = tempfile.mkstemp(prefix="ctl_e2e_", suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path.replace(os.sep, '/')}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    # Seed departments & SLA settings matching init_db()
    with TestingSession() as db:
        pwd = Department(code="pwd", name="Public Works Department", description="Roads")
        health = Department(code="health", name="Health Department", description="Sanitation")
        db.add_all([pwd, health])
        db.flush()
        for cat, hrs in settings.DEFAULT_SLA_HOURS.items():
            db.add(SLASetting(category=cat, resolution_hours=hrs, escalation_hours=hrs + 12, auto_escalate=True))

        # Provision Officer & Admin directly (public register blocks non-citizen roles)
        officer = User(
            full_name="Officer E2E",
            email="officer_e2e@civic.test",
            mobile="9988776655",
            password_hash=hash_password("OfficerPass1!"),
            role="officer",
            employee_id="EMP-E2E-1",
            ward="Ward 5",
            department_id=pwd.id,
            is_verified=True,
            is_active=True,
        )
        officer2 = User(
            full_name="Officer Backup",
            email="officer2_e2e@civic.test",
            mobile="9988776600",
            password_hash=hash_password("OfficerPass2!"),
            role="officer",
            employee_id="EMP-E2E-2",
            ward="Ward 5",
            department_id=pwd.id,
            is_verified=True,
            is_active=True,
        )
        admin = User(
            full_name="Admin E2E",
            email="admin_e2e@civic.test",
            mobile="9111222333",
            password_hash=hash_password("AdminPass1!"),
            role="admin",
            is_verified=True,
            is_active=True,
        )
        db.add_all([officer, officer2, admin])
        db.commit()
        db.refresh(officer)
        db.refresh(officer2)
        db.refresh(admin)
        seeded = {"officer_id": officer.id, "officer2_id": officer2.id, "admin_id": admin.id}

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield client, TestingSession, seeded
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
        try:
            os.remove(db_path)
        except OSError:
            pass


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_full_end_to_end_system_lifecycle(isolated_env):
    client, SessionLocal, seeded = isolated_env

    # 1. Public registration blocks officer/admin
    assert client.post("/api/v1/auth/register", json={
        "full_name": "Bad Officer", "email": "bad@test.com", "password": "Password123!", "role": "officer"
    }).status_code == 403
    assert client.post("/api/v1/auth/register", json={
        "full_name": "Bad Admin", "email": "bad2@test.com", "password": "Password123!", "role": "admin"
    }).status_code == 403

    # 2. Citizen registration, OTP verify, login, password reset
    reg = client.post("/api/v1/auth/register", json={
        "full_name": "Citizen E2E",
        "email": "citizen_e2e@test.com",
        "password": "CitizenPass1!",
        "mobile": "9876543210",
        "ward": "Ward 5",
    })
    assert reg.status_code == 201, reg.text
    cit_token = reg.json()["access_token"]

    # Second citizen for cross-user isolation checks
    reg2 = client.post("/api/v1/auth/register", json={
        "full_name": "Other Citizen",
        "email": "other_citizen@test.com",
        "password": "CitizenPass2!",
    })
    assert reg2.status_code == 201
    other_cit_token = reg2.json()["access_token"]

    # OTP send & verify
    otp_send = client.post("/api/v1/auth/otp/send", json={"email": "citizen_e2e@test.com", "purpose": "login"})
    assert otp_send.status_code == 200
    otp_code = otp_send.json().get("debug_otp")
    assert otp_code and len(otp_code) == 6

    # Invalid OTP rejected
    assert client.post("/api/v1/auth/otp/verify", json={
        "email": "citizen_e2e@test.com", "code": "000000", "purpose": "login"
    }).status_code == 400

    otp_verify = client.post("/api/v1/auth/otp/verify", json={
        "email": "citizen_e2e@test.com", "code": otp_code, "purpose": "login"
    })
    assert otp_verify.status_code == 200
    assert otp_verify.json()["verified"] is True
    cit_token = otp_verify.json()["access_token"]

    # Password reset via OTP
    reset_otp = client.post("/api/v1/auth/otp/send", json={"email": "citizen_e2e@test.com", "purpose": "reset"}).json()["debug_otp"]
    reset_res = client.post("/api/v1/auth/password/reset", json={
        "email": "citizen_e2e@test.com", "code": reset_otp, "new_password": "NewCitizenPass9!"
    })
    assert reset_res.status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "citizen_e2e@test.com", "password": "CitizenPass1!"}).status_code == 401
    new_login = client.post("/api/v1/auth/login", json={"email": "citizen_e2e@test.com", "password": "NewCitizenPass9!"})
    assert new_login.status_code == 200
    cit_token = new_login.json()["access_token"]

    # 3. Citizen submits grievance + verify DB persistence, tracking ID, auto-assignment
    submit = client.post(
        "/api/v1/grievances",
        headers=_auth_header(cit_token),
        json={
            "title": "Deep pothole near school",
            "description": "Large pothole causing traffic hazard near Ward 5 bus stop.",
            "category": "road",
            "location_text": "Main Road, Ward 5",
            "ward": "Ward 5",
            "priority": "high",
        },
    )
    assert submit.status_code == 201, submit.text
    g = submit.json()
    tid = g["tracking_id"]
    assert tid.startswith("CLT-")
    assert g["status"] == "assigned"
    assert g["department"]["code"] == "pwd"
    assert g["assigned_officer"] is not None
    assert g["assigned_officer"]["id"] == seeded["officer_id"]

    # Upload before photo
    before_up = client.post(
        f"/api/v1/grievances/{tid}/evidence",
        headers=_auth_header(cit_token),
        data={"evidence_type": "before"},
        files={"file": ("before.jpg", io.BytesIO(_make_jpeg_bytes(b"B")), "image/jpeg")},
    )
    assert before_up.status_code == 201
    assert before_up.json()["ai_verified"] is True

    # Failed upload: disallowed extension
    bad_up = client.post(
        f"/api/v1/grievances/{tid}/evidence",
        headers=_auth_header(cit_token),
        data={"evidence_type": "before"},
        files={"file": ("malware.exe", io.BytesIO(b"MZ1234"), "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # 4. Officer login, process grievance, upload after evidence
    off_token = client.post("/api/v1/auth/login", json={
        "email": "officer_e2e@civic.test", "password": "OfficerPass1!"
    }).json()["access_token"]

    assert client.get("/api/v1/officer/dashboard", headers=_auth_header(off_token)).json()["summary"]["total_assigned"] == 1
    assert client.patch(
        f"/api/v1/grievances/{tid}/status",
        headers=_auth_header(off_token),
        json={"status": "in_progress", "note": "Repair crew dispatched"},
    ).status_code == 200

    after_up = client.post(
        f"/api/v1/grievances/{tid}/evidence",
        headers=_auth_header(off_token),
        data={"evidence_type": "after"},
        files={"file": ("after.jpg", io.BytesIO(_make_jpeg_bytes(b"C")), "image/jpeg")},
    )
    assert after_up.status_code == 201

    assert client.patch(
        f"/api/v1/grievances/{tid}/status",
        headers=_auth_header(off_token),
        json={"status": "resolved", "note": "Pothole filled and leveled"},
    ).status_code == 200

    # Officer verification queue includes uploaded evidence
    verifs = client.get("/api/v1/officer/verifications", headers=_auth_header(off_token))
    assert verifs.status_code == 200
    assert len(verifs.json()) >= 2

    # 5. Citizen reopens (No) with photo, then confirms (Yes) with photo
    reopen = client.post(
        f"/api/v1/grievances/{tid}/confirm",
        headers=_auth_header(cit_token),
        data={"resolved": "false", "feedback": "Patch already cracked"},
        files={"photo": ("no_proof.jpg", io.BytesIO(_make_jpeg_bytes(b"D")), "image/jpeg")},
    )
    assert reopen.status_code == 200
    assert reopen.json()["status"] == "reopened"

    assert client.patch(
        f"/api/v1/grievances/{tid}/status",
        headers=_auth_header(off_token),
        json={"status": "resolved", "note": "Re-paved properly"},
    ).status_code == 200

    close_res = client.post(
        f"/api/v1/grievances/{tid}/confirm",
        headers=_auth_header(cit_token),
        data={"resolved": "true", "feedback": "Fully fixed now"},
        files={"photo": ("yes_proof.jpg", io.BytesIO(_make_jpeg_bytes(b"E")), "image/jpeg")},
    )
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "closed"

    # 6. Admin verifies analytics, reassignment, SLA, audit logs, and hash-chain integrity
    adm_token = client.post("/api/v1/auth/login", json={
        "email": "admin_e2e@civic.test", "password": "AdminPass1!"
    }).json()["access_token"]

    adm_dash = client.get("/api/v1/admin/dashboard", headers=_auth_header(adm_token))
    assert adm_dash.status_code == 200
    assert adm_dash.json()["analytics"]["total_grievances"] == 1
    assert adm_dash.json()["ledger_integrity"]["valid"] is True

    reassign = client.patch(
        f"/api/v1/grievances/{tid}/assign",
        headers=_auth_header(adm_token),
        json={"officer_id": seeded["officer2_id"], "note": "Workload balance"},
    )
    assert reassign.status_code == 200
    assert reassign.json()["assigned_officer"]["id"] == seeded["officer2_id"]

    sla_upd = client.put(
        "/api/v1/admin/sla/road",
        headers=_auth_header(adm_token),
        json={"resolution_hours": 36, "escalation_hours": 48, "auto_escalate": True},
    )
    assert sla_upd.status_code == 200
    assert sla_upd.json()["resolution_hours"] == 36

    logs = client.get("/api/v1/admin/audit-logs", headers=_auth_header(adm_token))
    assert logs.status_code == 200
    assert len(logs.json()) >= 7

    # 7. Cross-role unauthorized access & private data masking
    # Public tracking masks officer email and mobile
    pub_track = client.get(f"/api/v1/grievances/track/{tid}")
    assert pub_track.status_code == 200
    assert "*" in pub_track.json()["assigned_officer"]["email"]
    assert "*" in pub_track.json()["assigned_officer"]["mobile"]

    # Another citizen cannot view private grievance details
    assert client.get(f"/api/v1/grievances/{tid}", headers=_auth_header(other_cit_token)).status_code == 403

    # Citizen cannot update status or hit officer/admin endpoints
    assert client.patch(f"/api/v1/grievances/{tid}/status", headers=_auth_header(cit_token), json={"status": "closed"}).status_code == 403
    assert client.get("/api/v1/officer/dashboard", headers=_auth_header(cit_token)).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers=_auth_header(cit_token)).status_code == 403

    # Officer cannot hit admin endpoints
    assert client.get("/api/v1/admin/dashboard", headers=_auth_header(off_token)).status_code == 403
    assert client.get("/api/v1/admin/users", headers=_auth_header(off_token)).status_code == 403

    # 8. Expired token, malformed token, missing token, invalid input
    expired_payload = {
        "sub": str(seeded["admin_id"]),
        "role": "admin",
        "email": "admin_e2e@civic.test",
        "iat": int((datetime.now(timezone.utc) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
    }
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/auth/me", headers=_auth_header(expired_token)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=_auth_header("not.a.jwt")).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/grievances", headers=_auth_header(cit_token), json={"title": "x", "description": "no"}).status_code == 422

    # 9. Tamper detection on audit ledger
    with SessionLocal() as db:
        blk = db.query(AuditLog).filter(AuditLog.block_index == 1).first()
        blk.payload_json = '{"tampered": true}'
        db.commit()
    verify_after_tamper = client.get("/api/v1/admin/audit-logs/verify", headers=_auth_header(adm_token)).json()
    assert verify_after_tamper["valid"] is False
    assert verify_after_tamper["broken_at_block"] == 1
