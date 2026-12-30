"""Audit logging and notification delivery/retry tests."""

from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from backend.audit.audit_log import record_audit_event
from backend.exceptions import AuthorizationError
from backend.services.notification_services import (
    mark_notification_read,
    process_delivery_retries,
)
from database.database import ActorContext


def test_record_audit_event_supports_system_actor() -> None:
    session = MagicMock()
    entry = record_audit_event(
        session,
        actor=ActorContext(actor_type="SYSTEM"),
        action="SLA_BREACHED",
        entity_type="grievance_sla_tracking",
        entity_id=uuid4(),
    )
    assert entry.actor_type == "SYSTEM"
    assert entry.actor_citizen_id is None
    assert entry.actor_staff_id is None


def test_notification_retry_handles_provider_failure_gracefully() -> None:
    notif = SimpleNamespace(
        notification_id=uuid4(),
        recipient_citizen_id=uuid4(),
        recipient_staff_id=None,
        title="Test",
        message="Msg",
    )
    delivery = SimpleNamespace(
        delivery_id=uuid4(),
        notification_id=notif.notification_id,
        channel="EMAIL",
        status="PENDING",
        attempt_count=0,
        next_retry_at=None,
        last_error=None,
        sent_at=None,
    )
    session = MagicMock()
    session.scalars.return_value.all.return_value = [delivery]
    session.get.return_value = notif

    class FailingProvider:
        def send(self, **_kwargs) -> None:
            raise RuntimeError("SMTP unavailable")

    processed = process_delivery_retries(session, provider=FailingProvider(), max_attempts=3)
    assert len(processed) == 1
    assert delivery.status == "FAILED"
    assert delivery.attempt_count == 1
    assert delivery.next_retry_at is not None
    assert "SMTP unavailable" in delivery.last_error


def test_citizen_cannot_mark_other_users_notification_read() -> None:
    notif = SimpleNamespace(
        notification_id=uuid4(),
        recipient_citizen_id=uuid4(),
        recipient_staff_id=None,
        is_read=False,
    )
    session = MagicMock()
    session.get.return_value = notif

    with pytest.raises(AuthorizationError):
        mark_notification_read(
            session,
            actor=ActorContext(actor_type="CITIZEN", actor_id=uuid4(), role="CITIZEN"),
            notification_id=notif.notification_id,
        )
