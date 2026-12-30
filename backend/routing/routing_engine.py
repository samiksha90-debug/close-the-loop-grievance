"""Officer eligibility and workload-aware grievance routing engine."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.exceptions import AuthorizationError, InvalidStateTransitionError, NotFoundError
from database.database import ActorContext
from database.models import (
    Grievance,
    GrievanceAssignment,
    OfficerCategory,
    OfficerProfile,
    StaffAccount,
)


def find_eligible_officers(
    session: Session,
    *,
    department_id: UUID,
    category_id: UUID | None = None,
) -> list[OfficerProfile]:
    """Return active, verified officers in department, prioritizing category specialists."""
    stmt = (
        select(OfficerProfile)
        .join(StaffAccount, StaffAccount.staff_id == OfficerProfile.officer_id)
        .where(
            OfficerProfile.department_id == department_id,
            OfficerProfile.verification_status == "VERIFIED",
            StaffAccount.role == "OFFICER",
            StaffAccount.account_status == "ACTIVE",
        )
    )
    if category_id is not None:
        stmt = stmt.join(
            OfficerCategory, OfficerCategory.officer_id == OfficerProfile.officer_id
        ).where(OfficerCategory.category_id == category_id)
    return list(session.scalars(stmt).all())


def select_least_loaded_officer(
    session: Session, *, department_id: UUID, category_id: UUID
) -> OfficerProfile | None:
    """Select an eligible officer with the fewest active assignments."""
    candidates = find_eligible_officers(
        session, department_id=department_id, category_id=category_id
    )
    if not candidates:
        candidates = find_eligible_officers(session, department_id=department_id)
    if not candidates:
        return None

    candidate_ids = [c.officer_id for c in candidates]
    counts = dict(
        session.execute(
            select(GrievanceAssignment.officer_id, func.count(GrievanceAssignment.assignment_id))
            .where(
                GrievanceAssignment.officer_id.in_(candidate_ids),
                GrievanceAssignment.is_active.is_(True),
            )
            .group_by(GrievanceAssignment.officer_id)
        ).all()
    )
    return min(candidates, key=lambda officer: counts.get(officer.officer_id, 0))


def assign_grievance_to_officer(
    session: Session,
    *,
    actor: ActorContext,
    grievance_id: UUID,
    officer_id: UUID,
    reason: str | None = None,
) -> GrievanceAssignment:
    """Assign or reassign a grievance to an eligible active verified officer."""
    if actor.actor_type != "STAFF" or actor.actor_id is None:
        raise AuthorizationError("Only authorized staff may assign grievances.")

    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    if grievance.status in ("CLOSED", "REJECTED"):
        raise InvalidStateTransitionError(
            f"Cannot assign officer to a {grievance.status} grievance."
        )

    if actor.role == "ADMIN":
        if (
            actor.admin_type == "DEPARTMENT_ADMIN"
            and actor.department_id != grievance.department_id
        ):
            raise AuthorizationError(
                "Department Admin can only assign grievances in their own department."
            )
    elif actor.role == "OFFICER":
        if actor.department_id != grievance.department_id:
            raise AuthorizationError(
                "Officers cannot assign grievances outside their department."
            )
    else:
        raise AuthorizationError("Insufficient privileges to assign grievances.")

    officer = session.get(OfficerProfile, officer_id)
    staff = session.get(StaffAccount, officer_id)
    if (
        officer is None
        or staff is None
        or staff.role != "OFFICER"
        or staff.account_status != "ACTIVE"
        or officer.verification_status != "VERIFIED"
    ):
        raise AuthorizationError("Target officer must have an ACTIVE, VERIFIED profile.")
    if officer.department_id != grievance.department_id:
        raise AuthorizationError("Target officer must belong to the grievance department.")

    now = datetime.now(UTC)
    existing = session.scalar(
        select(GrievanceAssignment).where(
            GrievanceAssignment.grievance_id == grievance_id,
            GrievanceAssignment.is_active.is_(True),
        )
    )
    if existing is not None:
        existing.is_active = False
        existing.unassigned_at = now
        session.flush()

    assignment = GrievanceAssignment(
        grievance_id=grievance_id,
        officer_id=officer_id,
        assigned_by=actor.actor_id,
        assignment_reason=reason,
        is_active=True,
    )
    session.add(assignment)
    session.flush()

    record_audit_event(
        session,
        actor=actor,
        action="GRIEVANCE_ASSIGNED",
        entity_type="grievance_assignments",
        entity_id=assignment.assignment_id,
        new_values={
            "grievance_id": str(grievance_id),
            "officer_id": str(officer_id),
            "reason": reason,
        },
    )
    return assignment
