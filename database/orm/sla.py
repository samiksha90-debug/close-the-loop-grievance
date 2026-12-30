"""SLA management ORM models: sla_policies, grievance_sla_tracking, sla_escalations."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from database.database import Base


class SlaPolicy(Base):
    """Configurable SLA policy scoped by department, category, and priority."""

    __tablename__ = "sla_policies"

    policy_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    department_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=True,
    )
    category_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievance_categories.category_id", ondelete="RESTRICT"),
        nullable=True,
    )
    priority: Mapped[str | None] = mapped_column(String(20), nullable=True)
    response_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    escalation_warning_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    use_working_days: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "priority IS NULL OR priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')",
            name="priority_check",
        ),
        CheckConstraint("response_hours > 0", name="response_hours_check"),
        CheckConstraint("resolution_hours > 0", name="resolution_hours_check"),
        CheckConstraint("escalation_warning_hours > 0", name="escalation_warning_hours_check"),
    )


class GrievanceSlaTracking(Base):
    """Per-grievance SLA clock, pause tracking, and breach state."""

    __tablename__ = "grievance_sla_tracking"

    sla_tracking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    policy_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sla_policies.policy_id", ondelete="RESTRICT"),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_paused_seconds: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("0")
    )
    breached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_breached: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("total_paused_seconds >= 0", name="total_paused_seconds_check"),
        Index(
            "idx_sla_tracking_active_due",
            due_at,
            postgresql_where=text("completed_at IS NULL AND paused_at IS NULL AND is_breached = false"),
        ),
    )


class SlaEscalation(Base):
    """Immutable log of SLA escalations."""

    __tablename__ = "sla_escalations"

    escalation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    sla_tracking_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievance_sla_tracking.sla_tracking_id", ondelete="RESTRICT"),
        nullable=False,
    )
    escalation_level: Mapped[int] = mapped_column(Integer, nullable=False)
    escalated_to_staff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    escalated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("escalation_level > 0", name="escalation_level_check"),
        CheckConstraint("LENGTH(TRIM(reason)) > 0", name="reason_check"),
        UniqueConstraint("grievance_id", "escalation_level", name="uq_grievance_escalation_level"),
        Index("idx_sla_escalations_staff", escalated_to_staff_id, escalated_at.desc()),
    )
