"""Automatic SLA escalation service."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from backend.sla.sla_engine import evaluate_sla
from database.models import Grievance, GrievanceStatusHistory, Notification, SLASetting, User


def run_sla_escalations(db: Session) -> dict:
    """Scan open grievances and escalate any that breached SLA with auto_escalate enabled."""
    now = datetime.now(timezone.utc)
    auto_map = {
        s.category.lower(): s.auto_escalate
        for s in db.query(SLASetting).all()
    }

    open_grievances = (
        db.query(Grievance)
        .filter(Grievance.status.in_(["submitted", "assigned", "in_progress", "reopened"]))
        .all()
    )
    admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True)).all()

    escalated_ids: list[str] = []
    for g in open_grievances:
        if not auto_map.get(g.category.lower(), True):
            continue
        sla = evaluate_sla(g, now=now)
        if not sla["is_breached"]:
            continue

        old_status = g.status
        g.status = "escalated"
        g.priority = "high"
        g.updated_at = now

        db.add(
            GrievanceStatusHistory(
                grievance_id=g.id,
                from_status=old_status,
                to_status="escalated",
                note="Auto-escalated due to SLA breach",
                changed_by_user_id=None,
            )
        )

        for admin in admins:
            db.add(
                Notification(
                    user_id=admin.id,
                    grievance_id=g.id,
                    title=f"SLA Breach Escalation: {g.tracking_id}",
                    message=f"Grievance '{g.title}' breached its SLA and was auto-escalated.",
                )
            )

        append_audit_block(
            db=db,
            action="sla_escalated",
            grievance_id=g.id,
            actor_user_id=None,
            payload={
                "tracking_id": g.tracking_id,
                "from_status": old_status,
                "sla_due_at": sla["due_at"],
                "hours_overdue": abs(sla["hours_remaining"] or 0.0),
            },
        )
        escalated_ids.append(g.tracking_id)

    db.commit()
    return {
        "checked": len(open_grievances),
        "escalated_count": len(escalated_ids),
        "escalated_tracking_ids": escalated_ids,
    }
