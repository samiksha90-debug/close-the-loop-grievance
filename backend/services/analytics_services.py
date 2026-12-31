"""Analytics aggregation service for admin reports and dashboards."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.sla.sla_engine import evaluate_sla
from database.models import Department, Grievance, User


def get_system_analytics(db: Session) -> dict:
    total = db.query(func.count(Grievance.id)).scalar() or 0

    status_rows = (
        db.query(Grievance.status, func.count(Grievance.id))
        .group_by(Grievance.status)
        .all()
    )
    by_status = {status: count for status, count in status_rows}

    category_rows = (
        db.query(Grievance.category, func.count(Grievance.id))
        .group_by(Grievance.category)
        .all()
    )
    by_category = {cat: count for cat, count in category_rows}

    dept_rows = (
        db.query(Department.name, func.count(Grievance.id))
        .outerjoin(Grievance, Grievance.department_id == Department.id)
        .group_by(Department.id, Department.name)
        .all()
    )
    by_department = {name: count for name, count in dept_rows}

    open_grievances = (
        db.query(Grievance)
        .filter(Grievance.status.notin_(["resolved", "closed", "rejected"]))
        .all()
    )
    sla_breached = sum(1 for g in open_grievances if evaluate_sla(g)["is_breached"])
    sla_at_risk = sum(1 for g in open_grievances if evaluate_sla(g)["status"] == "at_risk")

    resolved_count = by_status.get("resolved", 0) + by_status.get("closed", 0)
    resolution_rate = round((resolved_count / total) * 100.0, 1) if total > 0 else 0.0

    user_counts = dict(
        db.query(User.role, func.count(User.id)).group_by(User.role).all()
    )

    return {
        "total_grievances": total,
        "resolved_count": resolved_count,
        "open_count": len(open_grievances),
        "escalated_count": by_status.get("escalated", 0),
        "reopened_count": by_status.get("reopened", 0),
        "resolution_rate_percent": resolution_rate,
        "sla_breached_count": sla_breached,
        "sla_at_risk_count": sla_at_risk,
        "by_status": by_status,
        "by_category": by_category,
        "by_department": by_department,
        "users_by_role": user_counts,
    }
