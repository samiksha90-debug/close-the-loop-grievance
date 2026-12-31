"""Officer portal routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.routes.grievance import serialize_grievance
from backend.security.privacy import require_role
from backend.sla.sla_engine import evaluate_sla
from database.database import get_db
from database.models import Grievance, GrievanceEvidence, User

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


@router.get("/verifications")
def officer_verifications(
    current_user: User = Depends(require_role("officer", "admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(GrievanceEvidence).join(Grievance, GrievanceEvidence.grievance_id == Grievance.id)
    if current_user.role == "officer":
        query = query.filter(Grievance.assigned_officer_id == current_user.id)
    items = query.order_by(GrievanceEvidence.created_at.desc()).limit(200).all()
    return [
        {
            "id": ev.id,
            "grievance_id": ev.grievance_id,
            "tracking_id": ev.grievance.tracking_id if ev.grievance else None,
            "grievance_title": ev.grievance.title if ev.grievance else None,
            "grievance_status": ev.grievance.status if ev.grievance else None,
            "evidence_type": ev.evidence_type,
            "file_name": ev.file_name,
            "file_url": ev.file_path,
            "sha256_hash": ev.sha256_hash,
            "ai_verified": ev.ai_verified,
            "ai_confidence": ev.ai_confidence,
            "ai_notes": ev.ai_notes,
            "created_at": ev.created_at.isoformat() if ev.created_at else None,
        }
        for ev in items
    ]
