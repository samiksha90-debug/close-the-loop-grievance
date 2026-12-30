"""Notification ORM models: notifications, notification_deliveries, notification_preferences."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from database.database import Base


class Notification(Base):
    """In-app notification record for a citizen or staff recipient."""

    __tablename__ = "notifications"

    notification_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    recipient_citizen_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=True,
    )
    recipient_staff_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )
    grievance_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "(recipient_citizen_id IS NOT NULL AND recipient_staff_id IS NULL) "
            "OR (recipient_citizen_id IS NULL AND recipient_staff_id IS NOT NULL)",
            name="chk_notifications_recipient",
        ),
        CheckConstraint(
            "(is_read = FALSE AND read_at IS NULL) OR (is_read = TRUE AND read_at IS NOT NULL)",
            name="chk_notifications_read_state",
        ),
        Index(
            "idx_notifications_citizen_unread",
            recipient_citizen_id,
            created_at.desc(),
            postgresql_where=text("recipient_citizen_id IS NOT NULL"),
        ),
        Index(
            "idx_notifications_staff_unread",
            recipient_staff_id,
            created_at.desc(),
            postgresql_where=text("recipient_staff_id IS NOT NULL"),
        ),
    )


class NotificationDelivery(Base):
    """Outbound notification delivery attempt and retry state."""

    __tablename__ = "notification_deliveries"

    delivery_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    notification_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("notifications.notification_id", ondelete="RESTRICT"),
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'PENDING'")
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("channel IN ('IN_APP', 'EMAIL', 'SMS')", name="channel_check"),
        CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED', 'CANCELLED')",
            name="status_check",
        ),
        CheckConstraint("attempt_count >= 0", name="attempt_count_check"),
        Index(
            "idx_notification_deliveries_pending",
            next_retry_at,
            postgresql_where=text("status IN ('PENDING', 'FAILED')"),
        ),
    )


class NotificationPreference(Base):
    """Per-user notification channel preferences."""

    __tablename__ = "notification_preferences"

    preference_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    citizen_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    staff_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    email_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    sms_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    in_app_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "(citizen_id IS NOT NULL AND staff_id IS NULL) "
            "OR (citizen_id IS NULL AND staff_id IS NOT NULL)",
            name="chk_notification_preferences_owner",
        ),
    )
