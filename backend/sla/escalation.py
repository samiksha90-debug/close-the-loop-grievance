"""SLA breach escalation to supervisor officer or department/superior admin."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.services.notification_services import create_notification
from database.database import ActorContext
from database.models import (
    AdminProfile,
    Grievance,
    GrievanceAssignment,
    GrievanceSlaTracking,
    SlaEscalation,
    StaffReportingLine,
)


def _find_escalation_target(session: Session, grievance: Grievance) -> UUID | None:
    active_assignment = session.scalar(
        select(GrievanceAssignment).where(
            GrievanceAssignment.grievance_id == grievance.grievance_id,
            GrievanceAssignment.is_active.is_(True),
        )
    )
    if active_assignment is not None:
        sup_line = session.scalar(
            select(StaffReportingLine).where(
                StaffReportingLine.subordinate_officer_id == active_assignment.officer_id,
                StaffReportingLine.is_active.is_(True),
            )
        )
        if sup_line is not None:
            return sup_line.supervisor_officer_id

    dept_admin = session.scalar(
        select(AdminProfile).where(
            AdminProfile.admin_type == "DEPARTMENT_ADMIN",
            AdminProfile.department_id == grievance.department_id,
            AdminProfile.is_active.is_(True),
        )
    )
    if dept_admin is not None:
        return dept_admin.admin_id

    sup_admin = session.scalar(
        select(AdminProfile).where(
            AdminProfile.admin_type == "SUPERIOR_ADMIN",
            AdminProfile.is_active.is_(True),
        )
    )
    return sup_admin.admin_id if sup_admin else None


def escalate_breached_grievance(
    session: Session,
    *,
    tracking: GrievanceSlaTracking,
    reason: str = "SLA deadline exceeded",
) -> SlaEscalation | None:
    """Create the next escalation level record and notify the target supervisor/admin."""
    grievance = session.get(Grievance, tracking.grievance_id)
    if grievance is None:
        return None

    target_staff_id = _find_escalation_target(session, grievance)
    if target_staff_id is None:
        return None

    max_level = session.scalar(
        select(func.coalesce(func.max(SlaEscalation.escalation_level), 0)).where(
            SlaEscalation.grievance_id == grievance.grievance_id
        )
    )
    next_level = int(max_level or 0) + 1

    escalation = SlaEscalation(
        grievance_id=grievance.grievance_id,
        sla_tracking_id=tracking.sla_tracking_id,
        escalation_level=next_level,
        escalated_to_staff_id=target_staff_id,
        reason=reason,
    )
    session.add(escalation)
    session.flush()

    system_actor = ActorContext(actor_type="SYSTEM")
    record_audit_event(
        session,
        actor=system_actor,
        action="SLA_ESCALATED",
        entity_type="sla_escalations",
        entity_id=escalation.escalation_id,
        new_values={
            "grievance_id": str(grievance.grievance_id),
            "escalation_level": next_level,
            "escalated_to_staff_id": str(target_staff_id),
        },
    )
    create_notification(
        session,
        recipient_staff_id=target_staff_id,
        grievance_id=grievance.grievance_id,
        event_type="SLA_ESCALATION",
        title=f"SLA Escalation (Level {next_level}): #{grievance.tracking_number}",
        message=f"Grievance '{grievance.subject}' exceeded SLA deadline. Reason: {reason}",
    )
    return escalation
