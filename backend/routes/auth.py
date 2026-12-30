"""Authentication routes: citizen registration, citizen/staff login, officer self-registration."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.exceptions import AuthenticationError, ConflictError, NotFoundError, ValidationError
from backend.schemas import (
    CitizenProfileOut,
    CitizenRegisterRequest,
    LoginRequest,
    OfficerRegisterRequest,
    StaffAccountOut,
    TokenResponse,
)
from backend.security.privacy import create_access_token, hash_password, verify_password
from database.database import ActorContext, get_db, set_actor_context, transaction_scope
from database.models import (
    CitizenAccount,
    Designation,
    Institution,
    OfficerProfile,
    StaffAccount,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/citizens/register", response_model=CitizenProfileOut, status_code=status.HTTP_201_CREATED)
def register_citizen(
    payload: CitizenRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CitizenAccount:
    normalized_email = payload.email.strip().lower()
    with transaction_scope(db):
        existing = db.scalar(
            select(CitizenAccount).where(func.lower(CitizenAccount.email) == normalized_email)
        )
        if existing is not None:
            raise ConflictError("A citizen account with this email already exists.")

        citizen = CitizenAccount(
            full_name=payload.full_name.strip(),
            email=normalized_email,
            password_hash=hash_password(payload.password),
            account_status="ACTIVE",
        )
        db.add(citizen)
        db.flush()
        actor = ActorContext(actor_type="CITIZEN", actor_id=citizen.citizen_id, role="CITIZEN")
        set_actor_context(db, actor)
        record_audit_event(
            db,
            actor=actor,
            action="CITIZEN_REGISTERED",
            entity_type="citizen_accounts",
            entity_id=citizen.citizen_id,
        )
        return citizen


@router.post("/citizens/login", response_model=TokenResponse)
def login_citizen(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    citizen = db.scalar(
        select(CitizenAccount).where(func.lower(CitizenAccount.email) == normalized_email)
    )
    if citizen is None or not verify_password(payload.password, citizen.password_hash):
        with transaction_scope(db):
            record_audit_event(
                db,
                actor=ActorContext(actor_type="SYSTEM"),
                action="CITIZEN_LOGIN_FAILED",
                entity_type="citizen_accounts",
                new_values={"email": normalized_email},
            )
        raise AuthenticationError("Invalid email or password.")
    if citizen.account_status != "ACTIVE":
        raise AuthenticationError("Citizen account is not active.")

    token = create_access_token(
        subject_id=citizen.citizen_id, actor_type="CITIZEN", role="CITIZEN"
    )
    return TokenResponse(
        access_token=token,
        actor_type="CITIZEN",
        role="CITIZEN",
        actor_id=citizen.citizen_id,
    )


@router.post("/officers/register", response_model=StaffAccountOut, status_code=status.HTTP_201_CREATED)
def register_officer(
    payload: OfficerRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> StaffAccount:
    """Public officer registration; remains PENDING_VERIFICATION until approved by admin."""
    normalized_email = payload.official_email.strip().lower()
    with transaction_scope(db):
        if db.scalar(select(StaffAccount).where(StaffAccount.employee_id == payload.employee_id.strip())) is not None:
            raise ConflictError("Employee ID is already registered.")
        if db.scalar(select(StaffAccount).where(func.lower(StaffAccount.official_email) == normalized_email)) is not None:
            raise ConflictError("Official email is already registered.")

        inst = db.get(Institution, payload.institution_id)
        desig = db.get(Designation, payload.designation_id)
        if inst is None or desig is None:
            raise NotFoundError("Institution or designation not found.")
        if inst.department_id != payload.department_id or desig.department_id != payload.department_id:
            raise ValidationError("Institution and designation must belong to the selected department.")

        staff = StaffAccount(
            employee_id=payload.employee_id.strip(),
            full_name=payload.full_name.strip(),
            official_email=normalized_email,
            mobile_number=payload.mobile_number.strip(),
            password_hash=hash_password(payload.password),
            role="OFFICER",
            account_status="PENDING_VERIFICATION",
        )
        db.add(staff)
        db.flush()

        db.add(
            OfficerProfile(
                officer_id=staff.staff_id,
                department_id=payload.department_id,
                institution_id=payload.institution_id,
                designation_id=payload.designation_id,
                verification_status="PENDING",
            )
        )
        db.flush()
        record_audit_event(
            db,
            actor=ActorContext(actor_type="STAFF", actor_id=staff.staff_id, role="OFFICER"),
            action="OFFICER_REGISTERED_PENDING",
            entity_type="staff_accounts",
            entity_id=staff.staff_id,
        )
        return staff


@router.post("/staff/login", response_model=TokenResponse)
def login_staff(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    staff = db.scalar(
        select(StaffAccount).where(func.lower(StaffAccount.official_email) == normalized_email)
    )
    if staff is None or not verify_password(payload.password, staff.password_hash):
        with transaction_scope(db):
            record_audit_event(
                db,
                actor=ActorContext(actor_type="SYSTEM"),
                action="STAFF_LOGIN_FAILED",
                entity_type="staff_accounts",
                new_values={"email": normalized_email},
            )
        raise AuthenticationError("Invalid email or password.")
    if staff.account_status != "ACTIVE":
        raise AuthenticationError(f"Staff account is {staff.account_status}.")

    token = create_access_token(
        subject_id=staff.staff_id, actor_type="STAFF", role=staff.role
    )
    return TokenResponse(
        access_token=token,
        actor_type="STAFF",
        role=staff.role,
        actor_id=staff.staff_id,
    )
