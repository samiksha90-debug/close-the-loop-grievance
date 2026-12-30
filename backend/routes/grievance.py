"""Grievance lifecycle, evidence, and reference lookup routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.evidence.verification import (
    download_evidence,
    list_grievance_evidence,
    upload_evidence,
)
from backend.exceptions import AuthorizationError, NotFoundError
from backend.grievance.registration import register_grievance
from backend.grievance.workflow import (
    assign_and_start_progress,
    respond_to_resolution,
    submit_resolution,
    transition_grievance_status,
)
from backend.routing.location_resolver import (
    list_active_categories,
    list_active_departments,
    list_active_districts,
)
from backend.schemas import (
    CategoryOut,
    DepartmentOut,
    DistrictOut,
    EvidenceOut,
    GrievanceAssignRequest,
    GrievanceCreateRequest,
    GrievanceOut,
    GrievanceStatusUpdateRequest,
    ResolutionCreateRequest,
    ResolutionOut,
    ResolutionRespondRequest,
    StatusHistoryOut,
)
from backend.security.privacy import (
    AuthenticatedUser,
    get_current_user,
    require_admin,
    require_citizen,
    require_verified_officer,
)
from database.database import get_db, set_actor_context, transaction_scope
from database.models import Grievance, GrievanceResolution, GrievanceStatusHistory

router = APIRouter(prefix="/grievances", tags=["grievances"])


@router.get("/reference/districts", response_model=list[DistrictOut])
def get_districts(db: Annotated[Session, Depends(get_db)]) -> list[object]:
    return list_active_districts(db)


@router.get("/reference/departments", response_model=list[DepartmentOut])
def get_departments(
    db: Annotated[Session, Depends(get_db)], district_id: UUID | None = None
) -> list[object]:
    return list_active_departments(db, district_id=district_id)


@router.get("/reference/categories", response_model=list[CategoryOut])
def get_categories(
    db: Annotated[Session, Depends(get_db)], department_id: UUID | None = None
) -> list[object]:
    return list_active_categories(db, department_id=department_id)


@router.post("", response_model=GrievanceOut, status_code=status.HTTP_201_CREATED)
def create_grievance(
    payload: GrievanceCreateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_citizen)],
    db: Annotated[Session, Depends(get_db)],
) -> Grievance:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        return register_grievance(
            db,
            actor=user.actor,
            district_id=payload.district_id,
            department_id=payload.department_id,
            category_id=payload.category_id,
            subject=payload.subject,
            description=payload.description,
            location_details=payload.location_details,
            priority=payload.priority,
        )


@router.get("/track/{tracking_number}", response_model=GrievanceOut)
def track_grievance_by_number(
    tracking_number: int,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Grievance:
    grievance = db.scalar(
        select(Grievance).where(Grievance.tracking_number == tracking_number)
    )
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if user.actor.actor_type == "CITIZEN" and grievance.citizen_id != user.actor.actor_id:
        raise AuthorizationError("Cannot view another citizen's grievance.")
    if user.actor.actor_type == "STAFF" and user.actor.admin_type != "SUPERIOR_ADMIN":
        if grievance.department_id != user.actor.department_id:
            raise AuthorizationError("Cannot view grievance outside your department.")
    return grievance


@router.get("/{grievance_id}/history", response_model=list[StatusHistoryOut])
def get_grievance_history(
    grievance_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[GrievanceStatusHistory]:
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if user.actor.actor_type == "CITIZEN" and grievance.citizen_id != user.actor.actor_id:
        raise AuthorizationError("Cannot view history for another citizen's grievance.")
    if user.actor.actor_type == "STAFF" and user.actor.admin_type != "SUPERIOR_ADMIN":
        if grievance.department_id != user.actor.department_id:
            raise AuthorizationError("Cannot view history outside your department.")
    stmt = (
        select(GrievanceStatusHistory)
        .where(GrievanceStatusHistory.grievance_id == grievance_id)
        .order_by(GrievanceStatusHistory.changed_at.asc())
    )
    return list(db.scalars(stmt).all())


@router.get("/{grievance_id}", response_model=GrievanceOut)
def get_grievance(
    grievance_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Grievance:
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if user.actor.actor_type == "CITIZEN" and grievance.citizen_id != user.actor.actor_id:
        raise AuthorizationError("Cannot view another citizen's grievance.")
    if user.actor.actor_type == "STAFF" and user.actor.admin_type != "SUPERIOR_ADMIN":
        if grievance.department_id != user.actor.department_id:
            raise AuthorizationError("Cannot view grievance outside your department.")
    return grievance


@router.post("/{grievance_id}/assign", status_code=status.HTTP_200_OK)
def assign_grievance(
    grievance_id: UUID,
    payload: GrievanceAssignRequest,
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        assignment = assign_and_start_progress(
            db,
            actor=user.actor,
            grievance_id=grievance_id,
            officer_id=payload.officer_id,
            reason=payload.reason,
        )
        return {"assignment_id": str(assignment.assignment_id), "status": "IN_PROGRESS"}


@router.patch("/{grievance_id}/status", response_model=GrievanceOut)
def update_grievance_status(
    grievance_id: UUID,
    payload: GrievanceStatusUpdateRequest,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Grievance:
    if user.actor.actor_type != "STAFF":
        raise AuthorizationError("Only authorized staff may update grievance status.")
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        return transition_grievance_status(
            db,
            actor=user.actor,
            grievance_id=grievance_id,
            new_status=payload.new_status,
            reason=payload.reason,
        )


@router.post("/{grievance_id}/resolutions", response_model=ResolutionOut, status_code=status.HTTP_201_CREATED)
def post_resolution(
    grievance_id: UUID,
    payload: ResolutionCreateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_verified_officer)],
    db: Annotated[Session, Depends(get_db)],
) -> GrievanceResolution:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        return submit_resolution(
            db,
            actor=user.actor,
            grievance_id=grievance_id,
            resolution_details=payload.resolution_details,
        )


@router.get("/{grievance_id}/resolutions", response_model=list[ResolutionOut])
def list_resolutions(
    grievance_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[GrievanceResolution]:
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if user.actor.actor_type == "CITIZEN" and grievance.citizen_id != user.actor.actor_id:
        raise AuthorizationError("Cannot view resolutions for another citizen's grievance.")
    stmt = (
        select(GrievanceResolution)
        .where(GrievanceResolution.grievance_id == grievance_id)
        .order_by(GrievanceResolution.submitted_at.desc())
    )
    return list(db.scalars(stmt).all())


@router.post("/resolutions/{resolution_id}/respond", response_model=ResolutionOut)
def respond_resolution(
    resolution_id: UUID,
    payload: ResolutionRespondRequest,
    user: Annotated[AuthenticatedUser, Depends(require_citizen)],
    db: Annotated[Session, Depends(get_db)],
) -> GrievanceResolution:
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        return respond_to_resolution(
            db,
            actor=user.actor,
            resolution_id=resolution_id,
            response=payload.response,
            response_details=payload.response_details,
        )


@router.post("/{grievance_id}/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
async def upload_grievance_evidence(
    grievance_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    evidence_type: str = Form(default="GENERAL"),
) -> object:
    content = await file.read()
    with transaction_scope(db):
        set_actor_context(db, user.actor)
        return upload_evidence(
            db,
            actor=user.actor,
            grievance_id=grievance_id,
            original_filename=file.filename or "upload",
            mime_type=file.content_type or "application/octet-stream",
            content=content,
            evidence_type=evidence_type,
        )


@router.get("/{grievance_id}/evidence", response_model=list[EvidenceOut])
def get_grievance_evidence_list(
    grievance_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[object]:
    return list_grievance_evidence(db, actor=user.actor, grievance_id=grievance_id)


@router.get("/evidence/{evidence_id}/download")
def download_grievance_evidence(
    evidence_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    record, data = download_evidence(db, actor=user.actor, evidence_id=evidence_id)
    return Response(
        content=data,
        media_type=record.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{record.original_filename}"'},
    )
