"""Core grievance API routes: submit, track, update status, evidence, Yes/No confirmation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from backend.evidence.verification import save_evidence_file
from backend.grievance.registration import register_grievance
from backend.grievance.workflow import record_citizen_confirmation, transition_status
from backend.security.privacy import get_current_user, mask_email, mask_mobile, require_role
from backend.sla.sla_engine import evaluate_sla
from database.database import get_db
from database.models import Grievance, User

router = APIRouter(prefix="/grievances", tags=["Grievances"])


class GrievanceCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5)
    category: str = Field(default="other", max_length=40)
    location_text: str = Field(default="", max_length=255)
    ward: str = Field(default="", max_length=64)
    latitude: float | None = None
    longitude: float | None = None
    priority: str = Field(default="medium")


class StatusUpdateRequest(BaseModel):
    status: str
    note: str = Field(default="")


class AssignOfficerRequest(BaseModel):
    officer_id: int
    note: str = Field(default="")


def serialize_grievance(
    g: Grievance,
    include_history: bool = True,
    mask_pii: bool = False,
) -> dict:
    officer = g.assigned_officer
    department = g.department
    data = {
        "id": g.id,
        "tracking_id": g.tracking_id,
        "title": g.title,
        "description": g.description,
        "category": g.category,
        "location_text": g.location_text,
        "ward": g.ward,
        "latitude": g.latitude,
        "longitude": g.longitude,
        "status": g.status,
        "priority": g.priority,
        "citizen_id": g.citizen_id,
        "citizen_confirmed": g.citizen_confirmed,
        "citizen_feedback": g.citizen_feedback,
        "ai_summary": g.ai_summary or "",
        "ai_suggested_category": g.ai_suggested_category,
        "ai_suggested_priority": g.ai_suggested_priority,
        "ai_confidence": g.ai_confidence,
        "duplicate_of_tracking_id": g.duplicate_of_tracking_id,
        "department": (
            {"id": department.id, "code": department.code, "name": department.name}
            if department
            else None
        ),
        "assigned_officer": (
            {
                "id": officer.id,
                "full_name": officer.full_name,
                "email": mask_email(officer.email) if mask_pii else officer.email,
                "mobile": mask_mobile(officer.mobile) if mask_pii else officer.mobile,
                "employee_id": officer.employee_id,
                "ward": officer.ward,
            }
            if officer
            else None
        ),
        "sla": evaluate_sla(g),
        "created_at": g.created_at.isoformat() if g.created_at else None,
        "updated_at": g.updated_at.isoformat() if g.updated_at else None,
        "resolved_at": g.resolved_at.isoformat() if g.resolved_at else None,
        "evidence": [
            {
                "id": ev.id,
                "evidence_type": ev.evidence_type,
                "file_name": ev.file_name,
                "file_url": ev.file_path,
                "sha256_hash": ev.sha256_hash,
                "ai_verified": ev.ai_verified,
                "ai_confidence": ev.ai_confidence,
                "ai_notes": ev.ai_notes,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in g.evidence
        ],
    }
    if include_history:
        data["history"] = [
            {
                "id": h.id,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "note": h.note,
                "changed_by_user_id": h.changed_by_user_id,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in g.history
        ]
    return data


def _get_grievance_or_404(db: Session, ref: str) -> Grievance:
    if ref.isdigit():
        g = db.query(Grievance).filter(Grievance.id == int(ref)).first()
    else:
        clean = ref.strip().lstrip("#")
        g = db.query(Grievance).filter(Grievance.tracking_id == clean).first()
    if not g:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance '{ref}' not found",
        )
    return g


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_grievance(
    payload: GrievanceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    grievance = register_grievance(
        db=db,
        citizen=current_user,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        location_text=payload.location_text,
        ward=payload.ward,
        latitude=payload.latitude,
        longitude=payload.longitude,
        priority=payload.priority,
    )
    return serialize_grievance(grievance)


@router.get("/track/{tracking_id}")
def track_grievance_public(tracking_id: str, db: Session = Depends(get_db)) -> dict:
    """Public/citizen tracking endpoint by tracking ID (e.g. CLT-2026-1001)."""
    clean = tracking_id.strip().lstrip("#")
    g = db.query(Grievance).filter(Grievance.tracking_id == clean).first()
    if not g:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No grievance found with tracking ID '{clean}'",
        )
    return serialize_grievance(g, mask_pii=True)


@router.get("")
def list_grievances(
    status_filter: str | None = None,
    category: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(Grievance)
    if current_user.role == "citizen":
        query = query.filter(Grievance.citizen_id == current_user.id)
    elif current_user.role == "officer":
        query = query.filter(Grievance.assigned_officer_id == current_user.id)

    if status_filter:
        query = query.filter(Grievance.status == status_filter.strip().lower())
    if category:
        query = query.filter(Grievance.category == category.strip().lower())

    items = query.order_by(Grievance.created_at.desc()).all()
    return [serialize_grievance(g, include_history=False) for g in items]


@router.get("/{grievance_ref}")
def get_grievance(
    grievance_ref: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    g = _get_grievance_or_404(db, grievance_ref)
    if current_user.role == "citizen" and g.citizen_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return serialize_grievance(g)


@router.patch("/{grievance_ref}/assign")
def assign_grievance_officer(
    grievance_ref: str,
    payload: AssignOfficerRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    """Manually assign or reassign a grievance to an active officer."""
    g = _get_grievance_or_404(db, grievance_ref)
    officer = (
        db.query(User)
        .filter(User.id == payload.officer_id, User.role == "officer", User.is_active.is_(True))
        .first()
    )
    if not officer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active officer not found",
        )

    old_officer_id = g.assigned_officer_id
    g.assigned_officer_id = officer.id
    if officer.department_id:
        g.department_id = officer.department_id
    if g.status == "submitted":
        g.status = "assigned"

    append_audit_block(
        db=db,
        action="grievance_reassigned",
        grievance_id=g.id,
        actor_user_id=current_user.id,
        payload={
            "tracking_id": g.tracking_id,
            "from_officer_id": old_officer_id,
            "to_officer_id": officer.id,
            "note": payload.note,
        },
    )
    db.commit()
    db.refresh(g)
    return serialize_grievance(g)


@router.patch("/{grievance_ref}/status")
def update_status(
    grievance_ref: str,
    payload: StatusUpdateRequest,
    current_user: User = Depends(require_role("officer", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    g = _get_grievance_or_404(db, grievance_ref)
    updated = transition_status(
        db=db,
        grievance=g,
        new_status=payload.status,
        actor=current_user,
        note=payload.note,
    )
    return serialize_grievance(updated)


@router.post("/{grievance_ref}/evidence", status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    grievance_ref: str,
    evidence_type: str = Form("supporting"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    g = _get_grievance_or_404(db, grievance_ref)
    if current_user.role == "citizen" and g.citizen_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    ev = await save_evidence_file(
        db=db,
        grievance_id=g.id,
        uploaded_by_user_id=current_user.id,
        evidence_type=evidence_type,
        upload=file,
    )
    append_audit_block(
        db=db,
        action="evidence_uploaded",
        grievance_id=g.id,
        actor_user_id=current_user.id,
        payload={
            "tracking_id": g.tracking_id,
            "evidence_type": ev.evidence_type,
            "file_name": ev.file_name,
            "sha256_hash": ev.sha256_hash,
            "ai_verified": ev.ai_verified,
        },
    )
    db.commit()
    db.refresh(ev)
    return {
        "id": ev.id,
        "grievance_id": g.id,
        "tracking_id": g.tracking_id,
        "evidence_type": ev.evidence_type,
        "file_name": ev.file_name,
        "file_url": ev.file_path,
        "sha256_hash": ev.sha256_hash,
        "ai_verified": ev.ai_verified,
        "ai_confidence": ev.ai_confidence,
        "ai_notes": ev.ai_notes,
    }


@router.post("/{grievance_ref}/confirm")
async def citizen_confirm_resolution(
    grievance_ref: str,
    resolved: bool = Form(...),
    feedback: str = Form(""),
    photo: UploadFile | None = File(default=None),
    current_user: User = Depends(require_role("citizen", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    """Citizen Yes/No confirmation endpoint with optional supporting photo."""
    g = _get_grievance_or_404(db, grievance_ref)
    if current_user.role == "citizen" and g.citizen_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    if photo and photo.filename:
        ev_type = "citizen_yes" if resolved else "citizen_no"
        await save_evidence_file(
            db=db,
            grievance_id=g.id,
            uploaded_by_user_id=current_user.id,
            evidence_type=ev_type,
            upload=photo,
        )

    updated = record_citizen_confirmation(
        db=db,
        grievance=g,
        citizen=current_user,
        resolved=resolved,
        feedback=feedback,
    )
    return serialize_grievance(updated)
