"""Append-only audit logging service."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.database import ActorContext
from database.models import AuditLog


def record_audit_event(
    session: Session,
    *,
    actor: ActorContext,
    action: str,
    entity_type: str,
    entity_id: UUID | None = None,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    """Insert an append-only audit record for CITIZEN, STAFF, or SYSTEM actors."""
    entry = AuditLog(
        actor_type=actor.actor_type,
        actor_citizen_id=actor.actor_id if actor.actor_type == "CITIZEN" else None,
        actor_staff_id=actor.actor_id if actor.actor_type == "STAFF" else None,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session.add(entry)
    session.flush()
    return entry


def list_audit_events(
    session: Session,
    *,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    """Query audit logs ordered newest first."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    stmt = stmt.limit(limit).offset(offset)
    return list(session.scalars(stmt).all())
