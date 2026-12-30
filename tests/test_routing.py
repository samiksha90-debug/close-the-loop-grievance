"""Grievance routing, classification alignment, and assignment authorization tests."""

from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from backend.exceptions import AuthorizationError, ValidationError
from backend.routing.location_resolver import resolve_grievance_classification
from backend.routing.routing_engine import assign_grievance_to_officer
from database.database import ActorContext


def test_classification_rejects_cross_district_department() -> None:
    d1, d2 = uuid4(), uuid4()
    district = SimpleNamespace(district_id=d1, status="ACTIVE")
    department = SimpleNamespace(department_id=uuid4(), district_id=d2, status="ACTIVE")
    session = MagicMock()
    session.get.side_effect = [district, department]

    with pytest.raises(ValidationError, match="selected district"):
        resolve_grievance_classification(
            session,
            district_id=d1,
            department_id=department.department_id,
            category_id=uuid4(),
        )


def test_dept_admin_cannot_assign_other_department_grievance() -> None:
    dept_a, dept_b = uuid4(), uuid4()
    grievance = SimpleNamespace(
        grievance_id=uuid4(), department_id=dept_b, status="UNDER_REVIEW"
    )
    session = MagicMock()
    session.get.return_value = grievance
    actor = ActorContext(
        actor_type="STAFF",
        actor_id=uuid4(),
        role="ADMIN",
        admin_type="DEPARTMENT_ADMIN",
        department_id=dept_a,
    )

    with pytest.raises(AuthorizationError, match="own department"):
        assign_grievance_to_officer(
            session, actor=actor, grievance_id=grievance.grievance_id, officer_id=uuid4()
        )
