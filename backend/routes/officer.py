"""Officer portal routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.routes.grievance import serialize_grievance
from backend.security.privacy import require_role
from backend.sla.sla_engine import evaluate_sla
from database.database import get_db
from database.models import Grievance, User

router = APIRouter(prefix="/officer", tags=["Officer Portal"])


@router.get("/dashboard")
def officer_dashboard(
    current_user: User = Depends(require_role("officer", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    query = db.query(Grievance)
    if current_user.role == "officer":
        query = query.filter(Grievance.assigned_officer_id == current_user.id)
    grievances = query.order_by(Grievance.created_at.desc()).all()

    open_list = [g for g in grievances if g.status not in {"resolved", "closed", "rejected"}]
    return {
        "officer": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "employee_id": current_user.employee_id,
            "ward": current_user.ward,
            "department": current_user.department.name if current_user.department else None,
        },
        "summary": {
            "total_assigned": len(grievances),
            "pending": len(open_list),
            "resolved": sum(1 for g in grievances if g.status in {"resolved", "closed"}),
            "sla_breached": sum(1 for g in open_list if evaluate_sla(g)["is_breached"]),
            "sla_at_risk": sum(1 for g in open_list if evaluate_sla(g)["status"] == "at_risk"),
        },
        "grievances": [serialize_grievance(g, include_history=False) for g in grievances],
    }
