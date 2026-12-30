"""Notification inbox, delivery retry queue, and pluggable external provider interface."""

from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.exceptions import AuthorizationError, NotFoundError
from database.database import ActorContext
from database.models import Notification, NotificationDelivery, NotificationPreference


class NotificationProvider(Protocol):
    """Abstract outbound notification provider (email/SMS)."""

    def send(self, *, channel: str, recipient: str, title: str, message: str) -> None:
        """Deliver notification or raise an exception on failure."""


def create_notification(
    session: Session,
    *,
    recipient_citizen_id: UUID | None = None,
    recipient_staff_id: UUID | None = None,
    grievance_id: UUID | None = None,
    event_type: str,
    title: str,
    message: str,
) -> Notification:
    """Persist an in-app notification and queue enabled delivery channels."""
    notif = Notification(
        recipient_citizen_id=recipient_citizen_id,
        recipient_staff_id=recipient_staff_id,
        grievance_id=grievance_id,
        event_type=event_type,
        title=title[:200],
        message=message,
        is_read=False,
    )
    session.add(notif)
    session.flush()

    pref = None
    if recipient_citizen_id is not None:
        pref = session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.citizen_id == recipient_citizen_id
            )
        )
    elif recipient_staff_id is not None:
        pref = session.scalar(
            select(NotificationPreference).where(
                NotificationPreference.staff_id == recipient_staff_id
            )
        )

    now = datetime.now(UTC)
    if pref is None or pref.in_app_enabled:
        session.add(
            NotificationDelivery(
                notification_id=notif.notification_id,
                channel="IN_APP",
                status="SENT",
                attempt_count=1,
                sent_at=now,
            )
        )
    if pref is not None and pref.email_enabled:
        session.add(
            NotificationDelivery(
                notification_id=notif.notification_id,
                channel="EMAIL",
                status="PENDING",
                attempt_count=0,
                next_retry_at=now,
            )
        )
    session.flush()
    return notif


def process_delivery_retries(
    session: Session,
    *,
    provider: NotificationProvider,
    max_attempts: int = 3,
) -> list[NotificationDelivery]:
    """Attempt pending/failed outbound deliveries without crashing app on provider failure."""
    now = datetime.now(UTC)
    pending = list(
        session.scalars(
            select(NotificationDelivery).where(
                NotificationDelivery.status.in_(("PENDING", "FAILED")),
                NotificationDelivery.attempt_count < max_attempts,
                (NotificationDelivery.next_retry_at.is_(None))
                | (NotificationDelivery.next_retry_at <= now),
            )
        ).all()
    )
    for delivery in pending:
        notif = session.get(Notification, delivery.notification_id)
        if notif is None:
            delivery.status = "CANCELLED"
            continue
        delivery.attempt_count += 1
        try:
            recipient = str(notif.recipient_citizen_id or notif.recipient_staff_id)
            provider.send(
                channel=delivery.channel,
                recipient=recipient,
                title=notif.title,
                message=notif.message,
            )
            delivery.status = "SENT"
            delivery.sent_at = now
            delivery.last_error = None
            delivery.next_retry_at = None
        except Exception as exc:
            delivery.last_error = str(exc)[:500]
            if delivery.attempt_count >= max_attempts:
                delivery.status = "FAILED"
                delivery.next_retry_at = None
            else:
                delivery.status = "FAILED"
                delivery.next_retry_at = now + timedelta(minutes=5 * delivery.attempt_count)
    session.flush()
    return pending


def list_actor_notifications(
    session: Session, *, actor: ActorContext, unread_only: bool = False
) -> list[Notification]:
    """List notifications belonging to the authenticated actor."""
    stmt = select(Notification).order_by(Notification.created_at.desc())
    if actor.actor_type == "CITIZEN":
        stmt = stmt.where(Notification.recipient_citizen_id == actor.actor_id)
    elif actor.actor_type == "STAFF":
        stmt = stmt.where(Notification.recipient_staff_id == actor.actor_id)
    else:
        return []
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return list(session.scalars(stmt.limit(100)).all())


def mark_notification_read(
    session: Session, *, actor: ActorContext, notification_id: UUID
) -> Notification:
    """Mark a notification read after verifying ownership."""
    notif = session.get(Notification, notification_id)
    if notif is None:
        raise NotFoundError("Notification not found.")
    if actor.actor_type == "CITIZEN" and notif.recipient_citizen_id != actor.actor_id:
        raise AuthorizationError("Cannot modify another user's notification.")
    if actor.actor_type == "STAFF" and notif.recipient_staff_id != actor.actor_id:
        raise AuthorizationError("Cannot modify another user's notification.")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(UTC)
        session.flush()
    return notif
