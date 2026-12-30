"""Administration ORM models: districts, departments, institutions, designations, categories."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.database import Base

if TYPE_CHECKING:
    from database.orm.grievance import Grievance
    from database.orm.hierarchy import OfficerCategory, OfficerProfile
    from database.orm.identity import AdminProfile


class District(Base):
    """Administrative district."""

    __tablename__ = "districts"

    district_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    district_name: Mapped[str] = mapped_column(String(150), nullable=False)
    district_code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    state_name: Mapped[str] = mapped_column(
        String(100), nullable=False, server_default=text("'Maharashtra'")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    departments: Mapped[list["Department"]] = relationship(back_populates="district")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_check"),
        Index(
            "uq_district_name_state",
            func.lower(district_name),
            func.lower(state_name),
            unique=True,
        ),
    )


class Department(Base):
    """Government department scoped to a district."""

    __tablename__ = "departments"

    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    district_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("districts.district_id", ondelete="RESTRICT"),
        nullable=False,
    )
    department_name: Mapped[str] = mapped_column(String(150), nullable=False)
    department_code: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    district: Mapped["District"] = relationship(back_populates="departments")
    institutions: Mapped[list["Institution"]] = relationship(back_populates="department")
    designations: Mapped[list["Designation"]] = relationship(back_populates="department")
    categories: Mapped[list["GrievanceCategory"]] = relationship(back_populates="department")
    admins: Mapped[list["AdminProfile"]] = relationship(back_populates="department")
    officers: Mapped[list["OfficerProfile"]] = relationship(back_populates="department")
    grievances: Mapped[list["Grievance"]] = relationship(back_populates="department")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_check"),
        UniqueConstraint("district_id", "department_code", name="uq_department_code_per_district"),
        Index(
            "uq_department_name_per_district",
            district_id,
            func.lower(department_name),
            unique=True,
        ),
        Index("idx_departments_district", district_id),
    )


class Institution(Base):
    """Government institution belonging to one department."""

    __tablename__ = "institutions"

    institution_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    institution_name: Mapped[str] = mapped_column(String(200), nullable=False)
    institution_code: Mapped[str] = mapped_column(String(50), nullable=False)
    institution_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    department: Mapped["Department"] = relationship(back_populates="institutions")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_check"),
        UniqueConstraint("department_id", "institution_code", name="uq_institution_code_per_department"),
        Index(
            "uq_institution_name_per_department",
            department_id,
            func.lower(institution_name),
            unique=True,
        ),
        Index("idx_institutions_department", department_id),
    )


class Designation(Base):
    """Officer designation within a department."""

    __tablename__ = "designations"

    designation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    designation_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    hierarchy_level: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    department: Mapped["Department"] = relationship(back_populates="designations")

    __table_args__ = (
        CheckConstraint("hierarchy_level > 0", name="hierarchy_level_check"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_check"),
        Index(
            "uq_designation_per_department",
            department_id,
            func.lower(designation_name),
            unique=True,
        ),
        Index("idx_designations_department", department_id),
    )


class GrievanceCategory(Base):
    """Department-specific grievance category."""

    __tablename__ = "grievance_categories"

    category_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    department_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", ondelete="RESTRICT"),
        nullable=False,
    )
    category_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_sla_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    department: Mapped["Department"] = relationship(back_populates="categories")
    officer_links: Mapped[list["OfficerCategory"]] = relationship(back_populates="category")

    __table_args__ = (
        CheckConstraint(
            "default_sla_hours IS NULL OR default_sla_hours > 0",
            name="default_sla_hours_check",
        ),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status_check"),
        Index(
            "uq_category_name_per_department",
            department_id,
            func.lower(category_name),
            unique=True,
        ),
        Index("idx_categories_department", department_id),
    )
