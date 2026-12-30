"""Reporting and analytics queries for administrative dashboards."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.models import Grievance, GrievanceSlaTracking


def get_grievance_summary(
    session: Session, *, department_id: UUID | None = None
) -> dict[str, object]:
    """Return grievance counts by status and SLA breach count."""
    stmt = select(Grievance.status, func.count(Grievance.grievance_id)).group_by(Grievance.status)
    if department_id is not None:
        stmt = stmt.where(Grievance.department_id == department_id)
    status_counts = {status: int(cnt) for status, cnt in session.execute(stmt).all()}

    breach_stmt = select(func.count(GrievanceSlaTracking.sla_tracking_id)).join(
        Grievance, Grievance.grievance_id == GrievanceSlaTracking.grievance_id
    ).where(GrievanceSlaTracking.is_breached.is_(True))
    if department_id is not None:
        breach_stmt = breach_stmt.where(Grievance.department_id == department_id)
    breached_count = int(session.scalar(breach_stmt) or 0)

    total = sum(status_counts.values())
    return {
        "total_grievances": total,
        "by_status": status_counts,
        "sla_breached_count": breached_count,
    }
