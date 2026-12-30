"""End-to-end API contract, authorization boundary, and frontend serving tests."""

from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.main import app
from backend.security.privacy import AuthenticatedUser, get_current_user
from database.database import ActorContext


def test_security_headers_present(api_client: TestClient) -> None:
    resp = api_client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


def test_frontend_portal_assets_and_pages_served(api_client: TestClient) -> None:
    js_resp = api_client.get("/portal/assets/api.js")
    assert js_resp.status_code == 200
    assert "IncursionAPI" in js_resp.text

    login_resp = api_client.get("/portal/login_registration%20(2).html")
    assert login_resp.status_code == 200
    assert "assets/api.js" in login_resp.text

    form_resp = api_client.get("/portal/citizen/new_service_request_form.html")
    assert form_resp.status_code == 200
    assert "../assets/api.js" in form_resp.text


def test_cross_role_access_isolation_on_routes(api_client: TestClient) -> None:
    citizen_user = AuthenticatedUser(
        actor=ActorContext(actor_type="CITIZEN", actor_id=uuid4(), role="CITIZEN"),
        email="citizen@example.com",
        full_name="Citizen One",
    )
    app.dependency_overrides[get_current_user] = lambda: citizen_user
    try:
        assert api_client.get("/api/v1/admin/grievances").status_code == 403
        assert api_client.get("/api/v1/admin/audit-logs").status_code == 403
        assert api_client.get("/api/v1/officer/grievances").status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_department_admin_cannot_access_superior_admin_endpoints(api_client: TestClient) -> None:
    dept_admin = AuthenticatedUser(
        actor=ActorContext(
            actor_type="STAFF",
            actor_id=uuid4(),
            role="ADMIN",
            admin_type="DEPARTMENT_ADMIN",
            department_id=uuid4(),
        ),
        email="dadmin@example.com",
        full_name="Dept Admin",
    )
    app.dependency_overrides[get_current_user] = lambda: dept_admin
    try:
        assert api_client.get("/api/v1/admin/audit-logs").status_code == 403
        assert api_client.get("/api/v1/admin/citizens").status_code == 403
        resp = api_client.post(
            "/api/v1/admin/department-admins",
            json={
                "employee_id": "EMP-999",
                "full_name": "Unauthorized Admin",
                "official_email": "unauth@example.com",
                "mobile_number": "9000000099",
                "password": "StrongPassword123",
                "department_id": str(uuid4()),
            },
        )
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_pending_officer_blocked_from_officer_endpoints(api_client: TestClient) -> None:
    pending_officer = AuthenticatedUser(
        actor=ActorContext(
            actor_type="STAFF",
            actor_id=uuid4(),
            role="OFFICER",
            department_id=uuid4(),
        ),
        email="pending@example.com",
        full_name="Pending Officer",
        verification_status="PENDING",
    )
    app.dependency_overrides[get_current_user] = lambda: pending_officer
    try:
        assert api_client.get("/api/v1/officer/grievances").status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_user, None)
