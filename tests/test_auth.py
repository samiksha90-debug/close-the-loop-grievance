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
