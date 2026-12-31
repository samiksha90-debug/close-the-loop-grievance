"""Automatic department and officer routing engine for grievances."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from config.config import settings
from database.models import Department, Grievance, SLASetting, User

CATEGORY_TO_DEPARTMENT: dict[str, str] = {
    "road": "pwd",
    "roads": "pwd",
    "pothole": "pwd",
    "streetlight": "pwd",
    "drainage": "pwd",
    "pwd": "pwd",
    "garbage": "health",
    "sanitation": "health",
    "health": "health",
    "education": "education",
    "school": "education",
    "water": "water",
    "electricity": "electricity",
    "power": "electricity",
    "other": "pwd",
}


def resolve_department(db: Session, category: str) -> Department | None:
    """Resolve the Department record for a grievance category."""
    cat = (category or "other").strip().lower()
    dept_code = CATEGORY_TO_DEPARTMENT.get(cat, "pwd")
    dept = db.query(Department).filter(Department.code == dept_code).first()
    if dept:
        return dept
    return db.query(Department).order_by(Department.id.asc()).first()


def resolve_sla_due_at(db: Session, category: str) -> datetime:
    """Compute the SLA due timestamp from SLASetting (or default config)."""
    cat = (category or "other").strip().lower()
    setting = db.query(SLASetting).filter(SLASetting.category == cat).first()
    hours = (
        setting.resolution_hours
        if setting
        else settings.DEFAULT_SLA_HOURS.get(cat, settings.DEFAULT_SLA_HOURS["other"])
    )
    return datetime.now(timezone.utc) + timedelta(hours=hours)


def assign_officer(
    db: Session,
    department_id: int | None,
    ward: str = "",
) -> User | None:
    """Select an active officer using ward preference and least active workload."""
    query = db.query(User).filter(User.role == "officer", User.is_active.is_(True))
    if department_id is not None:
        dept_officers = query.filter(User.department_id == department_id).all()
    else:
        dept_officers = []

    candidates = dept_officers or query.all()
    if not candidates:
        return None

    # Prefer officers assigned to the same ward if any exist
    if ward:
        ward_lower = ward.strip().lower()
        ward_matches = [o for o in candidates if (o.ward or "").strip().lower() == ward_lower]
        if ward_matches:
            candidates = ward_matches

    # Pick least-loaded officer among active grievances
    open_counts = dict(
        db.query(Grievance.assigned_officer_id, func.count(Grievance.id))
        .filter(
            Grievance.assigned_officer_id.in_([o.id for o in candidates]),
            Grievance.status.notin_(["closed", "rejected"]),
        )
        .group_by(Grievance.assigned_officer_id)
        .all()
    )
    return min(candidates, key=lambda o: (open_counts.get(o.id, 0), o.id))
