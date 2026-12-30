"""Grievance workflow state-machine and resolution authorization tests."""

from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from backend.exceptions import AuthorizationError, InvalidStateTransitionError
from backend.grievance.workflow import (
    ALLOWED_TRANSITIONS,
    respond_to_resolution,
    submit_resolution,
    transition_grievance_status,
)
from database.database import ActorContext


def test_state_machine_terminal_states_have_no_outgoing_transitions() -> None:
    assert ALLOWED_TRANSITIONS["CLOSED"] == set()
    assert ALLOWED_TRANSITIONS["REJECTED"] == set()


def test_direct_closure_bypass_rejected() -> None:
    dept_id = uuid4()
    grievance = SimpleNamespace(
        grievance_id=uuid4(),
        citizen_id=uuid4(),
        department_id=dept_id,
        status="RESOLUTION_SUBMITTED",
        tracking_number=101,
    )
    session = MagicMock()
    session.get.return_value = grievance
    actor = ActorContext(
        actor_type="STAFF",
        actor_id=uuid4(),
        role="ADMIN",
        admin_type="SUPERIOR_ADMIN",
    )

    with pytest.raises(InvalidStateTransitionError, match="citizen response"):
        transition_grievance_status(
            session, actor=actor, grievance_id=grievance.grievance_id, new_status="CLOSED"
        )


def test_in_progress_requires_active_assignment() -> None:
    dept_id = uuid4()
    grievance = SimpleNamespace(
        grievance_id=uuid4(),
        citizen_id=uuid4(),
        department_id=dept_id,
        status="UNDER_REVIEW",
        tracking_number=102,
    )
    session = MagicMock()
    session.get.return_value = grievance
    session.scalar.return_value = None  # No active assignment
    actor = ActorContext(
        actor_type="STAFF",
        actor_id=uuid4(),
        role="ADMIN",
        admin_type="DEPARTMENT_ADMIN",
        department_id=dept_id,
    )

    with pytest.raises(InvalidStateTransitionError, match="active officer assignment"):
        transition_grievance_status(
            session, actor=actor, grievance_id=grievance.grievance_id, new_status="IN_PROGRESS"
        )


def test_citizen_cannot_respond_to_other_citizens_resolution() -> None:
    owner_id = uuid4()
    other_citizen = uuid4()
    grievance = SimpleNamespace(grievance_id=uuid4(), citizen_id=owner_id, tracking_number=103)
    resolution = SimpleNamespace(
        resolution_id=uuid4(), grievance_id=grievance.grievance_id, citizen_response="PENDING"
    )
    session = MagicMock()
    session.get.side_effect = [resolution, grievance]

    with pytest.raises(AuthorizationError, match="grievance owner"):
        respond_to_resolution(
            session,
            actor=ActorContext(actor_type="CITIZEN", actor_id=other_citizen, role="CITIZEN"),
            resolution_id=resolution.resolution_id,
            response="ACCEPTED",
        )


def test_non_assigned_officer_cannot_submit_resolution() -> None:
    officer_id = uuid4()
    other_officer_id = uuid4()
    grievance = SimpleNamespace(
        grievance_id=uuid4(), citizen_id=uuid4(), status="IN_PROGRESS", tracking_number=104
    )
    officer_profile = SimpleNamespace(officer_id=officer_id, verification_status="VERIFIED")
    staff_account = SimpleNamespace(staff_id=officer_id, account_status="ACTIVE")
    active_assignment = SimpleNamespace(officer_id=other_officer_id, is_active=True)

    session = MagicMock()
    session.get.side_effect = [grievance, officer_profile, staff_account]
    session.scalar.return_value = active_assignment

    with pytest.raises(AuthorizationError, match="currently assigned officer"):
        submit_resolution(
            session,
            actor=ActorContext(actor_type="STAFF", actor_id=officer_id, role="OFFICER"),
            grievance_id=grievance.grievance_id,
            resolution_details="Fixed the road.",
        )


def test_api_grievance_create_requires_auth(api_client) -> None:
    resp = api_client.post(
        "/api/v1/grievances",
        json={
            "district_id": str(uuid4()),
            "department_id": str(uuid4()),
            "category_id": str(uuid4()),
            "subject": "Unauthenticated test",
            "description": "Should fail with 401.",
        },
    )
    assert resp.status_code == 401
