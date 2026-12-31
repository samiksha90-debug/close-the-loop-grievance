"""Tests for auth registration, login, OTP, and /auth/me (requires pyjwt & httpx)."""

import pytest

pytest.importorskip("jwt")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.main import app


def test_register_login_and_me():
    client = TestClient(app)
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Citizen",
            "email": "test_citizen_auth@example.com",
            "password": "Password123!",
            "role": "citizen",
        },
    )
    assert res.status_code in (201, 409)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "test_citizen_auth@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "test_citizen_auth@example.com"

    # Public registration must reject elevated roles
    blocked = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Evil Admin",
            "email": "evil_admin@example.com",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert blocked.status_code == 403

    # Profile update & departments endpoint
    upd = client.patch(
        "/api/v1/auth/me",
        json={"ward": "Ward 9", "mobile": "9876543210"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert upd.status_code == 200
    assert upd.json()["ward"] == "Ward 9"

    depts = client.get("/api/v1/departments")
    assert depts.status_code == 200
    assert len(depts.json()) >= 1

    # Citizen cannot access admin endpoints
    forbid = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert forbid.status_code == 403

    # Read-all notifications works
    mark_all = client.patch(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert mark_all.status_code == 200
    assert "updated" in mark_all.json()

    # Unauthorized request returns 401
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401


def test_public_stats_endpoint():
    client = TestClient(app)
    res = client.get("/api/v1/public/stats")
    assert res.status_code == 200
    data = res.json()
    for key in ("citizens", "submitted", "verified_resolved", "under_process"):
        assert key in data
        assert isinstance(data[key], int)
        assert data[key] >= 0


def test_profile_updates_all_roles():
    """Verify PATCH /auth/me persists updates for citizen, officer, and admin accounts."""
    from backend.security.privacy import create_access_token, hash_password
    from database.database import SessionLocal
    from database.models import Department, User

    client = TestClient(app)
    db = SessionLocal()
    try:
        dept = db.query(Department).first()
        users = {}
        for role in ("citizen", "officer", "admin"):
            email = f"profile_test_{role}@example.com"
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    full_name=f"Initial {role.title()}",
                    email=email,
                    mobile="9000000000",
                    password_hash=hash_password("Password123!"),
                    role=role,
                    ward="Ward 1",
                    employee_id=f"EMP-{role[:3].upper()}-1" if role != "citizen" else None,
                    department_id=dept.id if (role == "officer" and dept) else None,
                    is_verified=True,
                )
                db.add(u)
                db.commit()
                db.refresh(u)
            users[role] = (u, create_access_token(user_id=u.id, role=u.role, email=u.email))
    finally:
        db.close()

    for role, (_u, tok) in users.items():
        headers = {"Authorization": f"Bearer {tok}"}
        payload = {
            "full_name": f"Updated {role.title()} Name",
            "mobile": "9123456789",
            "ward": f"Ward {role.title()} 22",
        }
        if role in ("officer", "admin"):
            payload["employee_id"] = f"EMP-{role[:3].upper()}-99"
        res = client.patch("/api/v1/auth/me", json=payload, headers=headers)
        assert res.status_code == 200
        body = res.json()
        assert body["full_name"] == payload["full_name"]
        assert body["mobile"] == payload["mobile"]
        assert body["ward"] == payload["ward"]
        if role in ("officer", "admin"):
            assert body["employee_id"] == payload["employee_id"]

        me = client.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["full_name"] == payload["full_name"]
        assert me.json()["ward"] == payload["ward"]
