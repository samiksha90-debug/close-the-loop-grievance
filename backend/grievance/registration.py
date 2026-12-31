"""Grievance registration service: creates record, routes officer, logs audit block."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from backend.routing.location_resolver import normalize_ward
from backend.routing.routing_engine import (
    assign_officer,
    resolve_department,
    resolve_sla_due_at,
)
from database.models import Grievance, GrievanceStatusHistory, Notification, User


def generate_tracking_id(db: Session) -> str:
    """Generate a unique human-readable tracking ID like #CLT-2026-1001."""
    year = datetime.now(timezone.utc).year
    last = db.query(Grievance).order_by(Grievance.id.desc()).first()
    seq = 1001 + (last.id if last else 0)
    candidate = f"CLT-{year}-{seq}"
    while db.query(Grievance).filter(Grievance.tracking_id == candidate).first():
        seq += 1
        candidate = f"CLT-{year}-{seq}"
    return candidate


def register_grievance(
    db: Session,
    citizen: User,
    title: str,
    description: str,
    category: str,
    location_text: str = "",
    ward: str = "",
    latitude: float | None = None,
    longitude: float | None = None,
    priority: str = "medium",
) -> Grievance:
    """Create a grievance, auto-route to department/officer, and record history & audit."""
    norm_category = (category or "other").strip().lower()
    norm_ward = normalize_ward(ward, location_text)
    department = resolve_department(db, norm_category)
    officer = assign_officer(db, department.id if department else None, norm_ward)
    sla_due_at = resolve_sla_due_at(db, norm_category)
    tracking_id = generate_tracking_id(db)

    initial_status = "assigned" if officer else "submitted"
    grievance = Grievance(
        tracking_id=tracking_id,
        title=title.strip(),
        description=description.strip(),
        category=norm_category,
        location_text=location_text.strip(),
        ward=norm_ward,
        latitude=latitude,
        longitude=longitude,
        status=initial_status,
        priority=(priority or "medium").strip().lower(),
        citizen_id=citizen.id,
        department_id=department.id if department else None,
        assigned_officer_id=officer.id if officer else None,
        sla_due_at=sla_due_at,
    )
    db.add(grievance)
    db.flush()

    db.add(
        GrievanceStatusHistory(
            grievance_id=grievance.id,
            from_status=None,
            to_status="submitted",
            note="Grievance submitted by citizen",
            changed_by_user_id=citizen.id,
        )
    )
    if officer:
        db.add(
            GrievanceStatusHistory(
                grievance_id=grievance.id,
                from_status="submitted",
                to_status="assigned",
                note=f"Auto-assigned to {officer.full_name} ({department.name if department else 'General'})",
                changed_by_user_id=None,
            )
        )
        db.add(
            Notification(
                user_id=officer.id,
                grievance_id=grievance.id,
                title=f"New Grievance Assigned: {tracking_id}",
                message=f"{grievance.title} ({norm_category}) has been assigned to you.",
            )
        )

    append_audit_block(
        db=db,
        action="grievance_registered",
        grievance_id=grievance.id,
        actor_user_id=citizen.id,
        payload={
            "tracking_id": tracking_id,
            "category": norm_category,
            "department_code": department.code if department else None,
            "assigned_officer_id": officer.id if officer else None,
            "ward": norm_ward,
            "priority": grievance.priority,
        },
    )

    db.commit()
    db.refresh(grievance)
    return grievance
