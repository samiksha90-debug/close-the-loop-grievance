"""Citizen grievance registration service."""

from uuid import UUID

from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.exceptions import AuthorizationError, ValidationError
from backend.routing.location_resolver import resolve_grievance_classification
from backend.services.notification_services import create_notification
from backend.sla.sla_engine import start_sla_tracking
from database.database import ActorContext
from database.models import Grievance


def register_grievance(
    session: Session,
    *,
    actor: ActorContext,
    district_id: UUID,
    department_id: UUID,
    category_id: UUID,
    subject: str,
    description: str,
    location_details: str | None = None,
    priority: str = "NORMAL",
) -> Grievance:
    """Validate classification, persist grievance, start SLA tracking, and notify citizen."""
    if actor.actor_type != "CITIZEN" or actor.actor_id is None:
        raise AuthorizationError("Only authenticated citizens may submit grievances.")

    clean_subject = subject.strip()
    clean_desc = description.strip()
    if not clean_subject:
        raise ValidationError("Grievance subject cannot be empty.")
    if not clean_desc:
        raise ValidationError("Grievance description cannot be empty.")
    if priority not in ("LOW", "NORMAL", "HIGH", "URGENT"):
        raise ValidationError("Invalid grievance priority.")

    resolve_grievance_classification(
        session,
        district_id=district_id,
        department_id=department_id,
        category_id=category_id,
    )

    grievance = Grievance(
        citizen_id=actor.actor_id,
        department_id=department_id,
        category_id=category_id,
        district_id=district_id,
        subject=clean_subject,
        description=clean_desc,
        location_details=location_details.strip() if location_details else None,
        priority=priority,
        status="SUBMITTED",
    )
    session.add(grievance)
    session.flush()

    start_sla_tracking(session, grievance=grievance)

    record_audit_event(
        session,
        actor=actor,
        action="GRIEVANCE_SUBMITTED",
        entity_type="grievances",
        entity_id=grievance.grievance_id,
        new_values={
            "department_id": str(department_id),
            "category_id": str(category_id),
            "priority": priority,
        },
    )
    create_notification(
        session,
        recipient_citizen_id=actor.actor_id,
        grievance_id=grievance.grievance_id,
        event_type="GRIEVANCE_SUBMITTED",
        title=f"Grievance Submitted (#{grievance.tracking_number})",
        message=f"Your grievance '{clean_subject}' has been registered.",
    )
    return grievance
