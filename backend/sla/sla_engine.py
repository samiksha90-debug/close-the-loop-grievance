"""SLA policy resolution, deadline calculation, pause/resume, and breach detection."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from database.database import ActorContext
from database.models import Grievance, GrievanceCategory, GrievanceSlaTracking, SlaPolicy


def add_working_hours(start: datetime, hours: int) -> datetime:
    """Add hours skipping Saturday (5) and Sunday (6)."""
    remaining = hours
    current = start
    while remaining > 0:
        step = min(remaining, 1)
        current = current + timedelta(hours=step)
        if current.weekday() < 5:
            remaining -= step
    return current


def compute_due_at(started_at: datetime, hours: int, *, use_working_days: bool) -> datetime:
    """Compute SLA deadline in calendar or working hours."""
    if use_working_days:
        return add_working_hours(started_at, hours)
    return started_at + timedelta(hours=hours)


def resolve_sla_policy(
    session: Session,
    *,
    department_id: UUID,
    category_id: UUID,
    priority: str,
) -> SlaPolicy | None:
    """Find most specific active SLA policy (category+priority -> category -> department -> global)."""
    candidates = list(
        session.scalars(
            select(SlaPolicy).where(
                SlaPolicy.is_active.is_(True),
                (SlaPolicy.department_id == department_id) | SlaPolicy.department_id.is_(None),
                (SlaPolicy.category_id == category_id) | SlaPolicy.category_id.is_(None),
                (SlaPolicy.priority == priority) | SlaPolicy.priority.is_(None),
            )
        ).all()
    )
    if not candidates:
        return None

    def _specificity(policy: SlaPolicy) -> tuple[int, int, int]:
        return (
            1 if policy.category_id is not None else 0,
            1 if policy.department_id is not None else 0,
            1 if policy.priority is not None else 0,
        )

    return max(candidates, key=_specificity)


def start_sla_tracking(
    session: Session,
    *,
    grievance: Grievance,
) -> GrievanceSlaTracking | None:
    """Attach SLA tracking to a newly submitted grievance if a policy or category default exists."""
    policy = resolve_sla_policy(
        session,
        department_id=grievance.department_id,
        category_id=grievance.category_id,
        priority=grievance.priority,
    )
    if policy is None:
        category = session.get(GrievanceCategory, grievance.category_id)
        hours = category.default_sla_hours if category and category.default_sla_hours else 48
        policy = SlaPolicy(
            department_id=grievance.department_id,
            category_id=grievance.category_id,
            priority=None,
            response_hours=max(1, hours // 4),
            resolution_hours=hours,
            escalation_warning_hours=max(1, (hours * 3) // 4),
            is_active=True,
        )
        session.add(policy)
        session.flush()

    started = grievance.submitted_at or datetime.now(UTC)
    due = compute_due_at(
        started, policy.resolution_hours, use_working_days=policy.use_working_days
    )
    tracking = GrievanceSlaTracking(
        grievance_id=grievance.grievance_id,
        policy_id=policy.policy_id,
        started_at=started,
        due_at=due,
    )
    session.add(tracking)
    session.flush()
    return tracking


def pause_sla(session: Session, *, grievance_id: UUID) -> None:
    """Pause SLA clock (e.g., while waiting on citizen response)."""
    tracking = session.scalar(
        select(GrievanceSlaTracking).where(GrievanceSlaTracking.grievance_id == grievance_id)
    )
    if tracking and tracking.paused_at is None and tracking.completed_at is None:
        tracking.paused_at = datetime.now(UTC)
        session.flush()


def resume_sla(session: Session, *, grievance_id: UUID) -> None:
    """Resume paused SLA clock and shift due_at forward by paused duration."""
    tracking = session.scalar(
        select(GrievanceSlaTracking).where(GrievanceSlaTracking.grievance_id == grievance_id)
    )
    if tracking and tracking.paused_at is not None and tracking.completed_at is None:
        now = datetime.now(UTC)
        paused_delta = max(0, int((now - tracking.paused_at).total_seconds()))
        tracking.total_paused_seconds += paused_delta
        tracking.due_at = tracking.due_at + timedelta(seconds=paused_delta)
        tracking.paused_at = None
        session.flush()


def complete_sla(session: Session, *, grievance_id: UUID) -> None:
    """Mark SLA tracking completed on terminal grievance state."""
    tracking = session.scalar(
        select(GrievanceSlaTracking).where(GrievanceSlaTracking.grievance_id == grievance_id)
    )
    if tracking and tracking.completed_at is None:
        tracking.completed_at = datetime.now(UTC)
        tracking.paused_at = None
        session.flush()


def detect_overdue_slas(
    session: Session, *, as_of: datetime | None = None
) -> list[GrievanceSlaTracking]:
    """Flag unpaused, uncompleted SLA records whose due_at has passed."""
    now = as_of or datetime.now(UTC)
    stmt = select(GrievanceSlaTracking).where(
        GrievanceSlaTracking.completed_at.is_(None),
        GrievanceSlaTracking.paused_at.is_(None),
        GrievanceSlaTracking.is_breached.is_(False),
        GrievanceSlaTracking.due_at < now,
    )
    breached = list(session.scalars(stmt).all())
    system_actor = ActorContext(actor_type="SYSTEM")
    for item in breached:
        item.is_breached = True
        item.breached_at = now
        record_audit_event(
            session,
            actor=system_actor,
            action="SLA_BREACHED",
            entity_type="grievance_sla_tracking",
            entity_id=item.sla_tracking_id,
            new_values={"grievance_id": str(item.grievance_id), "due_at": item.due_at.isoformat()},
        )
    session.flush()
    return breached
