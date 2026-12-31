"""SLA breach calculation and status evaluation helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from database.models import Grievance


def evaluate_sla(grievance: Grievance, now: datetime | None = None) -> dict[str, Any]:
    """Return SLA status (on_track, at_risk, breached, or completed) and remaining hours."""
    if grievance.status in {"resolved", "closed", "rejected"}:
        return {
            "status": "completed",
            "is_breached": False,
            "hours_remaining": 0.0,
            "due_at": grievance.sla_due_at.isoformat() if grievance.sla_due_at else None,
        }

    if not grievance.sla_due_at:
        return {
            "status": "on_track",
            "is_breached": False,
            "hours_remaining": None,
            "due_at": None,
        }

    current = now or datetime.now(timezone.utc)
    due = grievance.sla_due_at
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)

    delta_hours = (due - current).total_seconds() / 3600.0
    if delta_hours < 0:
        sla_status = "breached"
    elif delta_hours <= 6.0:
        sla_status = "at_risk"
    else:
        sla_status = "on_track"

    return {
        "status": sla_status,
        "is_breached": delta_hours < 0,
        "hours_remaining": round(delta_hours, 2),
        "due_at": due.isoformat(),
    }
