"""Officer hierarchy ORM models: officer_profiles, staff_reporting_lines, officer_categories."""

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.database import Base

if TYPE_CHECKING:
    from database.orm.administration import Department, Designation, GrievanceCategory, Institution
    from database.orm.identity import StaffAccount


class OfficerProfile(Base):
    """Government officer organizational assignment and verification profile."""

    __tablename__ = "officer_profiles"

    officer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    institution_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("institutions.institution_id", ondelete="RESTRICT"),
        nullable=False,
    )
    designation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("designations.designation_id", ondelete="RESTRICT"),
        nullable=False,
    )
    verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'PENDING'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    staff: Mapped["StaffAccount"] = relationship(
        back_populates="officer_profile", foreign_keys=[officer_id]
    )
    department: Mapped["Department"] = relationship(back_populates="officers")
    institution: Mapped["Institution"] = relationship()
    designation: Mapped["Designation"] = relationship()
    category_links: Mapped[list["OfficerCategory"]] = relationship(back_populates="officer")

    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('PENDING', 'VERIFIED', 'REJECTED')",
            name="verification_status_check",
        ),
        Index("idx_officer_department", department_id),
        Index("idx_officer_institution", institution_id),
        Index("idx_officer_designation", designation_id),
    )


class StaffReportingLine(Base):
    """Officer-to-officer reporting hierarchy."""

    __tablename__ = "staff_reporting_lines"

    reporting_line_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    subordinate_officer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("officer_profiles.officer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    supervisor_officer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("officer_profiles.officer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    effective_from: Mapped[date] = mapped_column(
        Date, nullable=False, server_default=func.current_date()
    )
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "subordinate_officer_id <> supervisor_officer_id",
            name="chk_no_self_reporting",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_until >= effective_from",
            name="chk_reporting_dates",
        ),
        Index(
            "uq_active_reporting_subordinate",
            subordinate_officer_id,
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index("idx_reporting_supervisor", supervisor_officer_id),
    )


class OfficerCategory(Base):
    """Many-to-many mapping between officers and grievance categories."""

    __tablename__ = "officer_categories"

    officer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("officer_profiles.officer_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    category_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("grievance_categories.category_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        nullable=True,
    )

    officer: Mapped["OfficerProfile"] = relationship(back_populates="category_links")
    category: Mapped["GrievanceCategory"] = relationship(back_populates="officer_links")

    __table_args__ = (Index("idx_officer_categories_category", category_id),)
