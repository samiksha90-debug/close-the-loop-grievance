"""Citizen portal routes: profile and own grievances."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.schemas import CitizenProfileOut, CitizenProfileUpdateRequest, GrievanceOut
from backend.security.privacy import AuthenticatedUser, require_citizen
from database.database import get_db, set_actor_context, transaction_scope
from database.models import CitizenAccount, Grievance

router = APIRouter(prefix="/citizen", tags=["citizen"])


@router.get("/me", response_model=CitizenProfileOut)
def get_my_profile(
    user: Annotated[AuthenticatedUser, Depends(require_citizen)],
    db: Annotated[Session, Depends(get_db)],
) -> CitizenAccount:
    citizen = db.get(CitizenAccount, user.actor.actor_id)
    assert citizen is not None
    return citizen


@router.patch("/me", response_model=CitizenProfileOut)
def update_my_profile(
    payload: CitizenProfileUpdateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_citizen)],
    db: Annotated[Session, Depends(get_db)],
) -> CitizenAccount:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        citizen = db.get(CitizenAccount, user.actor.actor_id)
        assert citizen is not None
        old_name = citizen.full_name
        citizen.full_name = payload.full_name.strip()
        db.flush()
        record_audit_event(
            db,
            actor=user.actor,
            action="CITIZEN_PROFILE_UPDATED",
            entity_type="citizen_accounts",
            entity_id=citizen.citizen_id,
            old_values={"full_name": old_name},
            new_values={"full_name": citizen.full_name},
        )
        return citizen


@router.get("/grievances", response_model=list[GrievanceOut])
def list_my_grievances(
    user: Annotated[AuthenticatedUser, Depends(require_citizen)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Grievance]:
    stmt = (
        select(Grievance)
        .where(Grievance.citizen_id == user.actor.actor_id)
        .order_by(Grievance.submitted_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt).all())
