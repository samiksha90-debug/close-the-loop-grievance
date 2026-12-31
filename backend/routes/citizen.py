"""Citizen portal routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.routes.grievance import serialize_grievance
from backend.security.privacy import require_role
from database.database import get_db
from database.models import Grievance, User

router = APIRouter(prefix="/citizen", tags=["Citizen Portal"])


@router.get("/dashboard")
def citizen_dashboard(
    current_user: User = Depends(require_role("citizen", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    grievances = (
        db.query(Grievance)
        .filter(Grievance.citizen_id == current_user.id)
        .order_by(Grievance.created_at.desc())
        .all()
    )
    return {
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "ward": current_user.ward,
        },
        "summary": {
            "total": len(grievances),
            "open": sum(1 for g in grievances if g.status not in {"resolved", "closed", "rejected"}),
            "resolved": sum(1 for g in grievances if g.status in {"resolved", "closed"}),
            "reopened": sum(1 for g in grievances if g.status == "reopened"),
        },
        "grievances": [serialize_grievance(g, include_history=False) for g in grievances],
    }
