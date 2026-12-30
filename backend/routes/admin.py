"""Administrative routes: officer verification, department admin creation, analytics, audit."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.audit.audit_log import list_audit_events, record_audit_event
from backend.exceptions import AuthorizationError, ConflictError, NotFoundError
from backend.schemas import (
    CitizenProfileOut,
    CreateDepartmentAdminRequest,
    DepartmentCreateRequest,
    DepartmentOut,
    GrievanceOut,
    SlaPolicyCreateRequest,
    SlaPolicyOut,
    StaffAccountOut,
)
from backend.security.privacy import (
    AuthenticatedUser,
    hash_password,
    require_admin,
    require_superior_admin,
)
from backend.services.analytics_services import get_grievance_summary
from database.database import get_db, set_actor_context, transaction_scope
from database.models import (
    AdminProfile,
    CitizenAccount,
    Department,
    District,
    Grievance,
    OfficerProfile,
    SlaEscalation,
    SlaPolicy,
    StaffAccount,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/department-admins", response_model=StaffAccountOut, status_code=status.HTTP_201_CREATED)
def create_department_admin(
    payload: CreateDepartmentAdminRequest,
    user: Annotated[AuthenticatedUser, Depends(require_superior_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> StaffAccount:
    """Only Superior Admin may provision a Department Admin."""
    normalized_email = payload.official_email.strip().lower()
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        dept = db.get(Department, payload.department_id)
        if dept is None:
            raise NotFoundError("Department not found.")
        if db.scalar(select(StaffAccount).where(StaffAccount.employee_id == payload.employee_id.strip())) is not None:
            raise ConflictError("Employee ID already exists.")
        if db.scalar(select(StaffAccount).where(func.lower(StaffAccount.official_email) == normalized_email)) is not None:
            raise ConflictError("Official email already exists.")

        staff = StaffAccount(
            employee_id=payload.employee_id.strip(),
            full_name=payload.full_name.strip(),
            official_email=normalized_email,
            mobile_number=payload.mobile_number.strip(),
            password_hash=hash_password(payload.password),
            role="ADMIN",
            account_status="ACTIVE",
        )
        db.add(staff)
        db.flush()
        db.add(
            AdminProfile(
                admin_id=staff.staff_id,
                admin_type="DEPARTMENT_ADMIN",
                department_id=payload.department_id,
                is_active=True,
            )
        )
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="DEPARTMENT_ADMIN_CREATED",
            entity_type="admin_profiles",
            entity_id=staff.staff_id,
            new_values={"department_id": str(payload.department_id)},
        )
        return staff


@router.post("/officers/{officer_id}/verify", response_model=StaffAccountOut)
def verify_officer(
    officer_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> StaffAccount:
    """Approve a pending officer within the admin's authorized department."""
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        staff = db.get(StaffAccount, officer_id)
        officer = db.get(OfficerProfile, officer_id)
        if staff is None or officer is None or staff.role != "OFFICER":
            raise NotFoundError("Officer not found.")
        if (
            user.actor.admin_type == "DEPARTMENT_ADMIN"
            and officer.department_id != user.actor.department_id
        ):
            raise AuthorizationError("Department Admin can only verify officers in their own department.")

        staff.account_status = "ACTIVE"
        officer.verification_status = "VERIFIED"
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="OFFICER_VERIFIED",
            entity_type="officer_profiles",
            entity_id=officer_id,
        )
        return staff


@router.post("/staff/{staff_id}/suspend", response_model=StaffAccountOut)
def suspend_staff(
    staff_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> StaffAccount:
    """Suspend a staff account (Department Admin scoped to department)."""
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        staff = db.get(StaffAccount, staff_id)
        if staff is None:
            raise NotFoundError("Staff account not found.")
        if user.actor.admin_type == "DEPARTMENT_ADMIN":
            if staff.role == "ADMIN":
                raise AuthorizationError("Department Admin cannot suspend administrators.")
            officer = db.get(OfficerProfile, staff_id)
            if officer is None or officer.department_id != user.actor.department_id:
                raise AuthorizationError("Department Admin cannot suspend staff outside their department.")

        staff.account_status = "SUSPENDED"
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="STAFF_SUSPENDED",
            entity_type="staff_accounts",
            entity_id=staff_id,
        )
        return staff


@router.get("/analytics/summary")
def analytics_summary(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    dept_scope = (
        user.actor.department_id if user.actor.admin_type == "DEPARTMENT_ADMIN" else None
    )
    return get_grievance_summary(db, department_id=dept_scope)


@router.get("/audit-logs")
def get_audit_logs(
    user: Annotated[AuthenticatedUser, Depends(require_superior_admin)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, object]]:
    logs = list_audit_events(db, limit=limit, offset=offset)
    return [
        {
            "audit_id": str(item.audit_id),
            "actor_type": item.actor_type,
            "action": item.action,
            "entity_type": item.entity_type,
            "entity_id": str(item.entity_id) if item.entity_id else None,
            "record_hash": item.record_hash,
            "created_at": item.created_at.isoformat(),
        }
        for item in logs
    ]


@router.get("/grievances", response_model=list[GrievanceOut])
def admin_list_grievances(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[Grievance]:
    stmt = select(Grievance).order_by(Grievance.submitted_at.desc())
    if user.actor.admin_type == "DEPARTMENT_ADMIN":
        stmt = stmt.where(Grievance.department_id == user.actor.department_id)
    if status_filter:
        stmt = stmt.where(Grievance.status == status_filter)
    return list(db.scalars(stmt.limit(limit).offset(offset)).all())


@router.get("/officers")
def admin_list_officers(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    stmt = select(OfficerProfile, StaffAccount).join(
        StaffAccount, StaffAccount.staff_id == OfficerProfile.officer_id
    )
    if user.actor.admin_type == "DEPARTMENT_ADMIN":
        stmt = stmt.where(OfficerProfile.department_id == user.actor.department_id)
    rows = db.execute(stmt).all()
    return [
        {
            "officer_id": str(op.officer_id),
            "employee_id": sa.employee_id,
            "full_name": sa.full_name,
            "official_email": sa.official_email,
            "department_id": str(op.department_id),
            "verification_status": op.verification_status,
            "account_status": sa.account_status,
        }
        for op, sa in rows
    ]


@router.get("/citizens", response_model=list[CitizenProfileOut])
def admin_list_citizens(
    _user: Annotated[AuthenticatedUser, Depends(require_superior_admin)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[CitizenAccount]:
    stmt = select(CitizenAccount).order_by(CitizenAccount.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def admin_create_department(
    payload: DepartmentCreateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_superior_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Department:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        if db.get(District, payload.district_id) is None:
            raise NotFoundError("District not found.")
        dept = Department(
            district_id=payload.district_id,
            department_name=payload.department_name.strip(),
            department_code=payload.department_code.strip().upper(),
            description=payload.description,
            status="ACTIVE",
        )
        db.add(dept)
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="DEPARTMENT_CREATED",
            entity_type="departments",
            entity_id=dept.department_id,
        )
        return dept


@router.get("/sla-policies", response_model=list[SlaPolicyOut])
def admin_list_sla_policies(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SlaPolicy]:
    stmt = select(SlaPolicy).where(SlaPolicy.is_active.is_(True))
    if user.actor.admin_type == "DEPARTMENT_ADMIN":
        stmt = stmt.where(
            (SlaPolicy.department_id == user.actor.department_id)
            | SlaPolicy.department_id.is_(None)
        )
    return list(db.scalars(stmt).all())


@router.post("/sla-policies", response_model=SlaPolicyOut, status_code=status.HTTP_201_CREATED)
def admin_create_sla_policy(
    payload: SlaPolicyCreateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> SlaPolicy:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        dept_id = payload.department_id
        if user.actor.admin_type == "DEPARTMENT_ADMIN":
            dept_id = user.actor.department_id
        policy = SlaPolicy(
            department_id=dept_id,
            category_id=payload.category_id,
            priority=payload.priority,
            response_hours=payload.response_hours,
            resolution_hours=payload.resolution_hours,
            escalation_warning_hours=payload.escalation_warning_hours,
            use_working_days=payload.use_working_days,
            is_active=True,
        )
        db.add(policy)
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="SLA_POLICY_CREATED",
            entity_type="sla_policies",
            entity_id=policy.policy_id,
        )
        return policy


@router.get("/escalations")
def admin_list_escalations(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, object]]:
    stmt = (
        select(SlaEscalation, Grievance)
        .join(Grievance, Grievance.grievance_id == SlaEscalation.grievance_id)
        .order_by(SlaEscalation.escalated_at.desc())
    )
    if user.actor.admin_type == "DEPARTMENT_ADMIN":
        stmt = stmt.where(Grievance.department_id == user.actor.department_id)
    rows = db.execute(stmt.limit(100)).all()
    return [
        {
            "escalation_id": str(esc.escalation_id),
            "grievance_id": str(esc.grievance_id),
            "tracking_number": gr.tracking_number,
            "escalation_level": esc.escalation_level,
            "escalated_to_staff_id": str(esc.escalated_to_staff_id),
            "reason": esc.reason,
            "escalated_at": esc.escalated_at.isoformat(),
        }
        for esc, gr in rows
    ]
