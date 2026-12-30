"""Grievance workflow ORM models: grievances, grievance_assignments, grievance_resolutions."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.database import Base

if TYPE_CHECKING:
    from database.orm.administration import Department, District, GrievanceCategory
    from database.orm.evidence_audit import GrievanceEvidence, GrievanceStatusHistory
    from database.orm.identity import CitizenAccount


class Grievance(Base):
    """Core citizen grievance record."""

    __tablename__ = "grievances"

    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    tracking_number: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), nullable=False, unique=True
    )
    citizen_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("citizen_accounts.citizen_id", ondelete="RESTRICT"),
        nullable=False,
    )
    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    category_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievance_categories.category_id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    district_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("districts.district_id", ondelete="RESTRICT"),
        nullable=False,
    )
    location_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'SUBMITTED'")
    )
    priority: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'NORMAL'")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    citizen: Mapped["CitizenAccount"] = relationship(back_populates="grievances")
    department: Mapped["Department"] = relationship(back_populates="grievances")
    category: Mapped["GrievanceCategory"] = relationship()
    district: Mapped["District"] = relationship()
    assignments: Mapped[list["GrievanceAssignment"]] = relationship(back_populates="grievance")
    resolutions: Mapped[list["GrievanceResolution"]] = relationship(back_populates="grievance")
    evidence: Mapped[list["GrievanceEvidence"]] = relationship(back_populates="grievance")
    status_history: Mapped[list["GrievanceStatusHistory"]] = relationship(back_populates="grievance")

    __table_args__ = (
        CheckConstraint(
            "status IN ('SUBMITTED', 'UNDER_REVIEW', 'IN_PROGRESS', "
            "'RESOLUTION_SUBMITTED', 'DISPUTED', 'CLOSED', 'REJECTED')",
            name="status_check",
        ),
        CheckConstraint("priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')", name="priority_check"),
        CheckConstraint("subject = TRIM(subject)", name="subject_check"),
        CheckConstraint("LENGTH(TRIM(subject)) > 0", name="subject_check1"),
        CheckConstraint("LENGTH(TRIM(description)) > 0", name="description_check"),
        Index("idx_grievances_citizen", citizen_id),
        Index("idx_grievances_department_status", department_id, status),
        Index("idx_grievances_category", category_id),
        Index("idx_grievances_district", district_id),
        Index("idx_grievances_submitted_at", submitted_at.desc()),
    )


class GrievanceAssignment(Base):
    """Historical and active officer assignment records."""

    __tablename__ = "grievance_assignments"

    assignment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    officer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("officer_profiles.officer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=False,
    )
    assignment_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    unassigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )

    grievance: Mapped["Grievance"] = relationship(back_populates="assignments")

    __table_args__ = (
        CheckConstraint(
            "(is_active = TRUE AND unassigned_at IS NULL) "
            "OR (is_active = FALSE AND unassigned_at IS NOT NULL)",
            name="check",
        ),
        Index(
            "uq_one_active_assignment_per_grievance",
            grievance_id,
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index("idx_grievance_assignments_officer", officer_id),
        Index("idx_grievance_assignments_grievance", grievance_id),
    )


class GrievanceResolution(Base):
    """Officer-submitted resolutions and citizen acceptance/dispute responses."""

    __tablename__ = "grievance_resolutions"

    resolution_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    grievance_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievances.grievance_id", ondelete="RESTRICT"),
        nullable=False,
    )
    submitted_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("officer_profiles.officer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    resolution_details: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    citizen_response: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'PENDING'")
    )
    citizen_response_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    citizen_responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    grievance: Mapped["Grievance"] = relationship(back_populates="resolutions")

    __table_args__ = (
        CheckConstraint(
            "citizen_response IN ('PENDING', 'ACCEPTED', 'DISPUTED')",
            name="citizen_response_check",
        ),
        CheckConstraint("LENGTH(TRIM(resolution_details)) > 0", name="resolution_details_check"),
        CheckConstraint(
            "(citizen_response = 'PENDING' AND citizen_responded_at IS NULL) "
            "OR (citizen_response IN ('ACCEPTED', 'DISPUTED') AND citizen_responded_at IS NOT NULL)",
            name="check",
        ),
        Index(
            "uq_one_pending_resolution_per_grievance",
            grievance_id,
            unique=True,
            postgresql_where=text("citizen_response = 'PENDING'"),
        ),
        Index("idx_resolutions_grievance", grievance_id),
        Index("idx_resolutions_response", citizen_response),
    )
