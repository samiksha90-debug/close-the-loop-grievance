"""Grievance status workflow transitions and citizen confirmation logic."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from database.models import Grievance, GrievanceStatusHistory, Notification, User

VALID_TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"assigned", "in_progress", "rejected", "escalated"},
    "assigned": {"in_progress", "resolved", "rejected", "escalated"},
    "in_progress": {"resolved", "escalated", "rejected"},
    "escalated": {"in_progress", "resolved", "rejected"},
    "resolved": {"closed", "reopened"},
    "reopened": {"assigned", "in_progress", "resolved", "escalated"},
    "closed": set(),
    "rejected": set(),
}


def transition_status(
    db: Session,
    grievance: Grievance,
    new_status: str,
    actor: User,
    note: str = "",
) -> Grievance:
    """Validate and apply a workflow status transition, logging history and audit."""
    target = new_status.strip().lower()
    current = grievance.status.lower()

    if target == current:
        return grievance

    allowed = VALID_TRANSITIONS.get(current, set())
    if target not in allowed and actor.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition grievance from '{current}' to '{target}'",
        )

    grievance.status = target
    grievance.updated_at = datetime.now(timezone.utc)
    if target == "resolved":
        grievance.resolved_at = datetime.now(timezone.utc)

    db.add(
        GrievanceStatusHistory(
            grievance_id=grievance.id,
            from_status=current,
            to_status=target,
            note=note or f"Status updated to {target}",
            changed_by_user_id=actor.id,
        )
    )

    if grievance.citizen_id != actor.id:
        db.add(
            Notification(
                user_id=grievance.citizen_id,
                grievance_id=grievance.id,
                title=f"Update on {grievance.tracking_id}",
                message=f"Status changed from {current} to {target}."
                + (f" Note: {note}" if note else ""),
            )
        )

    append_audit_block(
        db=db,
        action="status_changed",
        grievance_id=grievance.id,
        actor_user_id=actor.id,
        payload={
            "tracking_id": grievance.tracking_id,
            "from_status": current,
            "to_status": target,
            "note": note,
        },
    )

    db.commit()
    db.refresh(grievance)
    return grievance


def record_citizen_confirmation(
    db: Session,
    grievance: Grievance,
    citizen: User,
    resolved: bool,
    feedback: str = "",
) -> Grievance:
    """Record citizen Yes/No resolution confirmation (Yes -> closed, No -> reopened)."""
    old_status = grievance.status
    grievance.citizen_confirmed = resolved
    if feedback:
        grievance.citizen_feedback = feedback.strip()

    target_status = "closed" if resolved else "reopened"
    grievance.status = target_status
    grievance.updated_at = datetime.now(timezone.utc)
    if resolved and not grievance.resolved_at:
        grievance.resolved_at = datetime.now(timezone.utc)

    db.add(
        GrievanceStatusHistory(
            grievance_id=grievance.id,
            from_status=old_status,
            to_status=target_status,
            note=feedback.strip()
            or (
                "Citizen confirmed issue is resolved"
                if resolved
                else "Citizen reported issue is not resolved — reopened"
            ),
            changed_by_user_id=citizen.id,
        )
    )

    if grievance.assigned_officer_id:
        db.add(
            Notification(
                user_id=grievance.assigned_officer_id,
                grievance_id=grievance.id,
                title=f"Citizen {'Confirmed' if resolved else 'Reopened'} {grievance.tracking_id}",
                message=feedback.strip()
                or (
                    "Citizen confirmed the grievance is resolved."
                    if resolved
                    else "Citizen reported the problem is still unresolved."
                ),
            )
        )

    append_audit_block(
        db=db,
        action="citizen_confirmed_yes" if resolved else "citizen_confirmed_no",
        grievance_id=grievance.id,
        actor_user_id=citizen.id,
        payload={
            "tracking_id": grievance.tracking_id,
            "confirmed": resolved,
            "new_status": target_status,
            "feedback": feedback.strip(),
        },
    )

    db.commit()
    db.refresh(grievance)
    return grievance
