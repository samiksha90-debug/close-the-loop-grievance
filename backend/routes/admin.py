"""Admin portal routes: analytics, SLA settings, role management, audit ledger."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.audit.audit_log import (
    append_audit_block,
    export_chain_proof,
    serialize_audit_block,
    verify_chain,
)
from backend.security.privacy import require_role
from backend.services.analytics_services import get_system_analytics
from backend.sla.escalation import run_sla_escalations
from database.database import get_db
from database.models import AuditLog, Department, SLASetting, User

router = APIRouter(prefix="/admin", tags=["Admin Portal"])


class SLAUpdateRequest(BaseModel):
    resolution_hours: int = Field(..., ge=1, le=720)
    escalation_hours: int = Field(..., ge=1, le=1000)
    auto_escalate: bool = True


class UserRoleUpdateRequest(BaseModel):
    role: str
    is_active: bool = True
    department_code: str | None = None


@router.get("/dashboard")
def admin_dashboard(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return {
        "analytics": get_system_analytics(db),
        "ledger_integrity": verify_chain(db),
    }


@router.get("/analytics")
def admin_analytics(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return get_system_analytics(db)


@router.get("/sla")
def get_sla_settings(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    items = db.query(SLASetting).order_by(SLASetting.category.asc()).all()
    return [
        {
            "id": s.id,
            "category": s.category,
            "resolution_hours": s.resolution_hours,
            "escalation_hours": s.escalation_hours,
            "auto_escalate": s.auto_escalate,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        }
        for s in items
    ]


@router.put("/sla/{category}")
def update_sla_setting(
    category: str,
    payload: SLAUpdateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    cat = category.strip().lower()
    setting = db.query(SLASetting).filter(SLASetting.category == cat).first()
    if not setting:
        setting = SLASetting(category=cat)
        db.add(setting)

    setting.resolution_hours = payload.resolution_hours
    setting.escalation_hours = payload.escalation_hours
    setting.auto_escalate = payload.auto_escalate
    db.flush()

    append_audit_block(
        db=db,
        action="sla_updated",
        actor_user_id=current_user.id,
        payload={
            "category": cat,
            "resolution_hours": payload.resolution_hours,
            "escalation_hours": payload.escalation_hours,
            "auto_escalate": payload.auto_escalate,
        },
    )
    db.commit()
    db.refresh(setting)
    return {
        "id": setting.id,
        "category": setting.category,
        "resolution_hours": setting.resolution_hours,
        "escalation_hours": setting.escalation_hours,
        "auto_escalate": setting.auto_escalate,
    }


@router.post("/sla/run-escalations")
def trigger_escalations(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return run_sla_escalations(db)


@router.get("/users")
def list_users(
    role: str | None = None,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(User)
    if role:
        query = query.filter(User.role == role.strip().lower())
    users = query.order_by(User.created_at.desc()).all()
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "mobile": u.mobile,
            "role": u.role,
            "employee_id": u.employee_id,
            "ward": u.ward,
            "department_code": u.department.code if u.department else None,
            "department_name": u.department.name if u.department else None,
            "is_verified": u.is_verified,
            "is_active": u.is_active,
        }
        for u in users
    ]


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    new_role = payload.role.strip().lower()
    if new_role not in {"citizen", "officer", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role must be citizen, officer, or admin",
        )

    old_role = user.role
    user.role = new_role
    user.is_active = payload.is_active

    if payload.department_code is not None:
        dept = (
            db.query(Department)
            .filter(Department.code == payload.department_code.strip().lower())
            .first()
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown department code: {payload.department_code}",
            )
        user.department_id = dept.id

    append_audit_block(
        db=db,
        action="user_role_updated",
        actor_user_id=current_user.id,
        payload={
            "target_user_id": user.id,
            "old_role": old_role,
            "new_role": new_role,
            "is_active": user.is_active,
        },
    )
    db.commit()
    db.refresh(user)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 100,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    blocks = (
        db.query(AuditLog)
        .order_by(AuditLog.block_index.desc())
        .limit(min(max(limit, 1), 500))
        .all()
    )
    return [serialize_audit_block(b) for b in blocks]


@router.get("/audit-logs/verify")
def verify_audit_ledger(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return verify_chain(db)


@router.get("/audit-logs/export")
def export_audit_proof(
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> dict:
    return export_chain_proof(db)


@router.get("/audit-logs/grievance/{grievance_id}")
def get_grievance_audit_trail(
    grievance_id: int,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    blocks = (
        db.query(AuditLog)
        .filter(AuditLog.grievance_id == grievance_id)
        .order_by(AuditLog.block_index.asc())
        .all()
    )
    return [serialize_audit_block(b) for b in blocks]
