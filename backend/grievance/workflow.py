"""Centralized grievance lifecycle workflow service."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.exceptions import (
    AuthorizationError,
    InvalidStateTransitionError,
    NotFoundError,
    ValidationError,
)
from backend.routing.routing_engine import assign_grievance_to_officer
from backend.services.notification_services import create_notification
from backend.sla.sla_engine import complete_sla, pause_sla, resume_sla
from database.database import ActorContext
from database.models import (
    Grievance,
    GrievanceAssignment,
    GrievanceResolution,
    OfficerProfile,
    StaffAccount,
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "SUBMITTED": {"UNDER_REVIEW", "REJECTED"},
    "UNDER_REVIEW": {"IN_PROGRESS", "REJECTED"},
    "IN_PROGRESS": {"RESOLUTION_SUBMITTED", "REJECTED"},
    "RESOLUTION_SUBMITTED": {"CLOSED", "DISPUTED"},
    "DISPUTED": {"IN_PROGRESS", "RESOLUTION_SUBMITTED"},
    "CLOSED": set(),
    "REJECTED": set(),
}


def _assert_staff_department_scope(actor: ActorContext, grievance: Grievance) -> None:
    if actor.actor_type != "STAFF" or actor.actor_id is None:
        raise AuthorizationError("Staff authorization required.")
    if actor.role == "ADMIN" and actor.admin_type == "SUPERIOR_ADMIN":
        return
    if actor.department_id != grievance.department_id:
        raise AuthorizationError("Staff cannot access grievances outside their department.")


def transition_grievance_status(
    session: Session,
    *,
    actor: ActorContext,
    grievance_id: UUID,
    new_status: str,
    reason: str | None = None,
) -> Grievance:
    """Perform an authorized grievance status transition (excluding direct resolution/closure bypass)."""
    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")

    _assert_staff_department_scope(actor, grievance)

    if new_status in ("CLOSED", "DISPUTED", "RESOLUTION_SUBMITTED"):
        raise InvalidStateTransitionError(
            f"Status {new_status} must be triggered via resolution submission or citizen response."
        )

    allowed = ALLOWED_TRANSITIONS.get(grievance.status, set())
    if new_status not in allowed:
        raise InvalidStateTransitionError(
            f"Invalid status transition from {grievance.status} to {new_status}."
        )

    if new_status == "IN_PROGRESS":
        active_assignment = session.scalar(
            select(GrievanceAssignment).where(
                GrievanceAssignment.grievance_id == grievance_id,
                GrievanceAssignment.is_active.is_(True),
            )
        )
        if active_assignment is None:
            raise InvalidStateTransitionError(
                "An active officer assignment is required before moving to IN_PROGRESS."
            )

    old_status = grievance.status
    grievance.status = new_status
    if new_status == "REJECTED":
        grievance.closed_at = datetime.now(UTC)
        complete_sla(session, grievance_id=grievance_id)
    session.flush()

    record_audit_event(
        session,
        actor=actor,
        action="GRIEVANCE_STATUS_CHANGED",
        entity_type="grievances",
        entity_id=grievance.grievance_id,
        old_values={"status": old_status},
        new_values={"status": new_status, "reason": reason},
    )
    create_notification(
        session,
        recipient_citizen_id=grievance.citizen_id,
        grievance_id=grievance.grievance_id,
        event_type="GRIEVANCE_STATUS_UPDATED",
        title=f"Grievance #{grievance.tracking_number} Status: {new_status}",
        message=f"Your grievance status changed from {old_status} to {new_status}.",
    )
    return grievance


def assign_and_start_progress(
    session: Session,
    *,
    actor: ActorContext,
    grievance_id: UUID,
    officer_id: UUID,
    reason: str | None = None,
) -> GrievanceAssignment:
    """Assign an eligible officer and advance SUBMITTED/UNDER_REVIEW grievance to IN_PROGRESS."""
    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    _assert_staff_department_scope(actor, grievance)

    assignment = assign_grievance_to_officer(
        session,
        actor=actor,
        grievance_id=grievance_id,
        officer_id=officer_id,
        reason=reason,
    )
    if grievance.status == "SUBMITTED":
        transition_grievance_status(
            session,
            actor=actor,
            grievance_id=grievance_id,
            new_status="UNDER_REVIEW",
            reason="Reviewed for assignment",
        )
    if grievance.status in ("UNDER_REVIEW", "DISPUTED"):
        transition_grievance_status(
            session,
            actor=actor,
            grievance_id=grievance_id,
            new_status="IN_PROGRESS",
            reason=reason or "Assigned to officer",
        )

    create_notification(
        session,
        recipient_staff_id=officer_id,
        grievance_id=grievance_id,
        event_type="GRIEVANCE_ASSIGNED",
        title=f"Assigned Grievance #{grievance.tracking_number}",
        message=f"You have been assigned grievance '{grievance.subject}'.",
    )
    return assignment


def submit_resolution(
    session: Session,
    *,
    actor: ActorContext,
    grievance_id: UUID,
    resolution_details: str,
) -> GrievanceResolution:
    """Assigned verified officer submits resolution and moves grievance to RESOLUTION_SUBMITTED."""
    if actor.actor_type != "STAFF" or actor.role != "OFFICER" or actor.actor_id is None:
        raise AuthorizationError("Only the assigned officer may submit a resolution.")

    clean_details = resolution_details.strip()
    if not clean_details:
        raise ValidationError("Resolution details cannot be empty.")

    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if grievance.status not in ("IN_PROGRESS", "DISPUTED"):
        raise InvalidStateTransitionError(
            "Resolution can only be submitted for an IN_PROGRESS or DISPUTED grievance."
        )

    officer = session.get(OfficerProfile, actor.actor_id)
    staff = session.get(StaffAccount, actor.actor_id)
    if (
        officer is None
        or staff is None
        or staff.account_status != "ACTIVE"
        or officer.verification_status != "VERIFIED"
    ):
        raise AuthorizationError("Only active, verified officers may submit resolutions.")

    active_assignment = session.scalar(
        select(GrievanceAssignment).where(
            GrievanceAssignment.grievance_id == grievance_id,
            GrievanceAssignment.is_active.is_(True),
        )
    )
    if active_assignment is None or active_assignment.officer_id != actor.actor_id:
        raise AuthorizationError("Only the currently assigned officer can submit this resolution.")

    pending = session.scalar(
        select(GrievanceResolution).where(
            GrievanceResolution.grievance_id == grievance_id,
            GrievanceResolution.citizen_response == "PENDING",
        )
    )
    if pending is not None:
        raise InvalidStateTransitionError("A pending resolution already exists for this grievance.")

    resolution = GrievanceResolution(
        grievance_id=grievance_id,
        submitted_by=actor.actor_id,
        resolution_details=clean_details,
        citizen_response="PENDING",
    )
    session.add(resolution)
    grievance.status = "RESOLUTION_SUBMITTED"
    pause_sla(session, grievance_id=grievance_id)
    session.flush()

    record_audit_event(
        session,
        actor=actor,
        action="RESOLUTION_SUBMITTED",
        entity_type="grievance_resolutions",
        entity_id=resolution.resolution_id,
        new_values={"grievance_id": str(grievance_id)},
    )
    create_notification(
        session,
        recipient_citizen_id=grievance.citizen_id,
        grievance_id=grievance_id,
        event_type="RESOLUTION_SUBMITTED",
        title=f"Resolution Submitted (#{grievance.tracking_number})",
        message="An officer has submitted a resolution. Please accept or dispute it.",
    )
    return resolution


def respond_to_resolution(
    session: Session,
    *,
    actor: ActorContext,
    resolution_id: UUID,
    response: str,
    response_details: str | None = None,
) -> GrievanceResolution:
    """Citizen owner accepts (CLOSED) or disputes (DISPUTED) a pending resolution."""
    if actor.actor_type != "CITIZEN" or actor.actor_id is None:
        raise AuthorizationError("Only the owning citizen may respond to a resolution.")
    if response not in ("ACCEPTED", "DISPUTED"):
        raise ValidationError("Citizen response must be ACCEPTED or DISPUTED.")

    resolution = session.get(GrievanceResolution, resolution_id)
    if resolution is None:
        raise NotFoundError("Resolution not found.")
    grievance = session.get(Grievance, resolution.grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if grievance.citizen_id != actor.actor_id:
        raise AuthorizationError("Only the grievance owner may respond to its resolution.")
    if resolution.citizen_response != "PENDING":
        raise InvalidStateTransitionError("Only a PENDING resolution can be accepted or disputed.")

    now = datetime.now(UTC)
    resolution.citizen_response = response
    resolution.citizen_response_details = response_details.strip() if response_details else None
    resolution.citizen_responded_at = now

    if response == "ACCEPTED":
        grievance.status = "CLOSED"
        grievance.closed_at = now
        complete_sla(session, grievance_id=grievance.grievance_id)
    else:
        grievance.status = "DISPUTED"
        grievance.closed_at = None
        resume_sla(session, grievance_id=grievance.grievance_id)

    session.flush()

    record_audit_event(
        session,
        actor=actor,
        action=f"RESOLUTION_{response}",
        entity_type="grievance_resolutions",
        entity_id=resolution.resolution_id,
        new_values={"grievance_id": str(grievance.grievance_id), "response": response},
    )

    active_assignment = session.scalar(
        select(GrievanceAssignment).where(
            GrievanceAssignment.grievance_id == grievance.grievance_id,
            GrievanceAssignment.is_active.is_(True),
        )
    )
    if active_assignment is not None:
        create_notification(
            session,
            recipient_staff_id=active_assignment.officer_id,
            grievance_id=grievance.grievance_id,
            event_type=f"RESOLUTION_{response}",
            title=f"Citizen {response.title()} (#{grievance.tracking_number})",
            message=f"Citizen {response.lower()} the submitted resolution.",
        )
    return resolution
