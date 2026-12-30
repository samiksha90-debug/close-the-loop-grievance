"""Evidence and audit ORM models: grievance_evidence, grievance_status_history, audit_logs."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.database import Base

if TYPE_CHECKING:
    from database.orm.grievance import Grievance


class GrievanceEvidence(Base):
    """Evidence metadata referencing isolated object/filesystem storage."""

    __tablename__ = "grievance_evidence"

    evidence_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploaded_by_citizen: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=True,
    )
    uploaded_by_staff: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    evidence_type: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'GENERAL'")
    )
    scan_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'PENDING'")
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    grievance: Mapped["Grievance"] = relationship(back_populates="evidence")

    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="file_size_bytes_check"),
        CheckConstraint(
            "evidence_type IN ('GENERAL', 'PHOTO', 'DOCUMENT', 'VIDEO', 'AUDIO', 'OTHER')",
            name="evidence_type_check",
        ),
        CheckConstraint(
            "scan_status IN ('PENDING', 'CLEAN', 'REJECTED')",
            name="scan_status_check",
        ),
        CheckConstraint(
            "(uploaded_by_citizen IS NOT NULL AND uploaded_by_staff IS NULL) "
            "OR (uploaded_by_citizen IS NULL AND uploaded_by_staff IS NOT NULL)",
            name="check",
        ),
        Index("idx_evidence_grievance", grievance_id),
        Index("idx_evidence_uploaded_at", uploaded_at.desc()),
    )


class GrievanceStatusHistory(Base):
    """Immutable log of grievance status transitions."""

    __tablename__ = "grievance_status_history"

    history_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by_citizen: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=True,
    )
    changed_by_staff: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )
    changed_by_system: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    grievance: Mapped["Grievance"] = relationship(back_populates="status_history")

    __table_args__ = (
        CheckConstraint(
            "new_status IN ('SUBMITTED', 'UNDER_REVIEW', 'IN_PROGRESS', "
            "'RESOLUTION_SUBMITTED', 'DISPUTED', 'CLOSED', 'REJECTED')",
            name="new_status_check",
        ),
        CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            "('SUBMITTED', 'UNDER_REVIEW', 'IN_PROGRESS', "
            "'RESOLUTION_SUBMITTED', 'DISPUTED', 'CLOSED', 'REJECTED')",
            name="previous_status_check",
        ),
        CheckConstraint(
            "(changed_by_citizen IS NOT NULL AND changed_by_staff IS NULL AND changed_by_system = FALSE) "
            "OR (changed_by_citizen IS NULL AND changed_by_staff IS NOT NULL AND changed_by_system = FALSE) "
            "OR (changed_by_citizen IS NULL AND changed_by_staff IS NULL AND changed_by_system = TRUE)",
            name="grievance_status_history_actor_check",
        ),
        Index("idx_status_history_grievance", grievance_id, changed_at.desc()),
    )


class AuditLog(Base):
    """General platform audit log."""

    __tablename__ = "audit_logs"

    audit_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    actor_citizen_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_staff_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'STAFF'")
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    old_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    record_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('CITIZEN', 'STAFF', 'SYSTEM')",
            name="audit_logs_actor_type_check",
        ),
        CheckConstraint(
            "(actor_type = 'CITIZEN' AND actor_citizen_id IS NOT NULL AND actor_staff_id IS NULL) "
            "OR (actor_type = 'STAFF' AND actor_citizen_id IS NULL AND actor_staff_id IS NOT NULL) "
            "OR (actor_type = 'SYSTEM' AND actor_citizen_id IS NULL AND actor_staff_id IS NULL)",
            name="audit_logs_actor_check",
        ),
        Index("idx_audit_actor_citizen", actor_citizen_id),
        Index("idx_audit_actor_staff", actor_staff_id),
        Index("idx_audit_entity", entity_type, entity_id),
        Index("idx_audit_created_at", created_at.desc()),
    )
