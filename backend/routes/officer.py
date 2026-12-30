"""Officer portal routes: assigned grievances and workload."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.schemas import GrievanceOut, StaffAccountOut
from backend.security.privacy import AuthenticatedUser, get_current_user, require_verified_officer
from database.database import get_db
from database.models import Grievance, GrievanceAssignment, OfficerProfile, StaffAccount

router = APIRouter(prefix="/officer", tags=["officer"])


@router.get("/me")
def get_officer_profile(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    staff = db.get(StaffAccount, user.actor.actor_id)
    officer = db.get(OfficerProfile, user.actor.actor_id)
    return {
        "staff": StaffAccountOut.model_validate(staff) if staff else None,
        "department_id": str(officer.department_id) if officer else None,
        "verification_status": officer.verification_status if officer else None,
    }


@router.get("/grievances", response_model=list[GrievanceOut])
def list_assigned_grievances(
    user: Annotated[AuthenticatedUser, Depends(require_verified_officer)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Grievance]:
    stmt = (
        select(Grievance)
        .join(GrievanceAssignment, GrievanceAssignment.grievance_id == Grievance.grievance_id)
        .where(
            GrievanceAssignment.officer_id == user.actor.actor_id,
            GrievanceAssignment.is_active.is_(True),
        )
        .order_by(Grievance.submitted_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status_filter:
        stmt = stmt.where(Grievance.status == status_filter)
    return list(db.scalars(stmt).all())
