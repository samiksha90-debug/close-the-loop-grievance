"""Authentication, JWT, password hashing, and RBAC dependency tests."""

from uuid import uuid4

import pytest

from backend.exceptions import AuthenticationError, AuthorizationError
from backend.security.privacy import (
    AuthenticatedUser,
    create_access_token,
    decode_access_token,
    hash_password,
    require_admin,
    require_citizen,
    require_superior_admin,
    require_verified_officer,
    verify_password,
)
from config.config import Settings
from database.database import ActorContext


def test_argon2id_password_hash_and_verify() -> None:
    hashed = hash_password("StrongTestPass!23")
    assert hashed.startswith("$argon2")
    assert verify_password("StrongTestPass!23", hashed) is True
    assert verify_password("WrongPassword!23", hashed) is False


def test_short_password_rejected() -> None:
    with pytest.raises(ValueError, match="at least 8"):
        hash_password("short")


def test_jwt_roundtrip_and_tamper_rejection() -> None:
    settings = Settings(jwt_secret_key="test-secret-key-at-least-32-bytes-long!")
    uid = uuid4()
    token = create_access_token(
        subject_id=uid, actor_type="CITIZEN", role="CITIZEN", settings=settings
    )
    decoded = decode_access_token(token, settings=settings)
    assert decoded["sub"] == str(uid)
    assert decoded["actor_type"] == "CITIZEN"

    with pytest.raises(AuthenticationError):
        decode_access_token(token + "tampered", settings=settings)


def test_rbac_role_isolation() -> None:
    citizen = AuthenticatedUser(
        actor=ActorContext(actor_type="CITIZEN", actor_id=uuid4(), role="CITIZEN"),
        email="c@example.com",
        full_name="Citizen",
    )
    pending_officer = AuthenticatedUser(
        actor=ActorContext(actor_type="STAFF", actor_id=uuid4(), role="OFFICER"),
        email="o@example.com",
        full_name="Officer",
        verification_status="PENDING",
    )
    dept_admin = AuthenticatedUser(
        actor=ActorContext(
            actor_type="STAFF",
            actor_id=uuid4(),
            role="ADMIN",
            admin_type="DEPARTMENT_ADMIN",
            department_id=uuid4(),
        ),
        email="da@example.com",
        full_name="Dept Admin",
    )

    assert require_citizen(citizen) == citizen
    with pytest.raises(AuthorizationError):
        require_admin(citizen)
    with pytest.raises(AuthorizationError):
        require_verified_officer(pending_officer)
    with pytest.raises(AuthorizationError):
        require_superior_admin(dept_admin)


def test_health_endpoint_does_not_leak_secrets(api_client) -> None:
    resp = api_client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert "database_url" not in body
    assert "postgres" not in str(body).lower()
