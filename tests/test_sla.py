"""SLA deadline calculation, pause/resume, and escalation tests."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from backend.sla.escalation import escalate_breached_grievance
from backend.sla.sla_engine import add_working_hours, compute_due_at, detect_overdue_slas


def test_calendar_and_working_day_sla_calculation() -> None:
    # Friday 2026-12-25 12:00 UTC
    friday = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
    cal_due = compute_due_at(friday, 24, use_working_days=False)
    assert cal_due == friday + timedelta(hours=24)

    # Working hours skip Saturday & Sunday
    work_due = add_working_hours(friday, 24)
    assert work_due.weekday() < 5
    assert work_due > cal_due


def test_detect_overdue_slas_flags_breached_records() -> None:
    past_due = datetime.now(UTC) - timedelta(hours=2)
    tracking = SimpleNamespace(
        sla_tracking_id=uuid4(),
        grievance_id=uuid4(),
        due_at=past_due,
        is_breached=False,
        breached_at=None,
    )
    session = MagicMock()
    session.scalars.return_value.all.return_value = [tracking]

    breached = detect_overdue_slas(session)
    assert len(breached) == 1
    assert tracking.is_breached is True
    assert tracking.breached_at is not None


def test_escalate_breached_grievance_increments_level() -> None:
    grievance = SimpleNamespace(
        grievance_id=uuid4(),
        department_id=uuid4(),
        tracking_number=555,
        subject="Water leakage",
    )
    tracking = SimpleNamespace(sla_tracking_id=uuid4(), grievance_id=grievance.grievance_id)
    supervisor_id = uuid4()

    session = MagicMock()
    session.get.return_value = grievance
    session.scalar.side_effect = [
        SimpleNamespace(officer_id=uuid4(), is_active=True),  # active assignment
        SimpleNamespace(supervisor_officer_id=supervisor_id, is_active=True),  # reporting line
        1,  # current max escalation level
        None,  # notification preference
    ]

    esc = escalate_breached_grievance(session, tracking=tracking)
    assert esc is not None
    assert esc.escalation_level == 2
    assert esc.escalated_to_staff_id == supervisor_id
