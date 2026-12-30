"""Identity ORM models: citizen_accounts, staff_accounts, admin_profiles."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.database import Base

if TYPE_CHECKING:
    from database.orm.administration import Department
    from database.orm.grievance import Grievance
    from database.orm.hierarchy import OfficerProfile


class CitizenAccount(Base):
    """Citizen user account."""

    __tablename__ = "citizen_accounts"

    citizen_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    account_status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'ACTIVE'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    grievances: Mapped[list["Grievance"]] = relationship(back_populates="citizen")

    __table_args__ = (
        CheckConstraint(
            "account_status IN ('ACTIVE', 'SUSPENDED', 'DEACTIVATED')",
            name="account_status_check",
        ),
        Index("uq_citizen_email_lower", func.lower(email), unique=True),
    )


class StaffAccount(Base):
    """Staff account (OFFICER or ADMIN)."""

    __tablename__ = "staff_accounts"

    staff_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    employee_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    official_email: Mapped[str] = mapped_column(String(255), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(15), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    account_status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'PENDING_VERIFICATION'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    admin_profile: Mapped["AdminProfile | None"] = relationship(back_populates="staff")
    officer_profile: Mapped["OfficerProfile | None"] = relationship(
        back_populates="staff", foreign_keys="[OfficerProfile.officer_id]"
    )

    __table_args__ = (
        CheckConstraint("role IN ('OFFICER', 'ADMIN')", name="role_check"),
        CheckConstraint(
            "account_status IN ('PENDING_VERIFICATION', 'ACTIVE', 'SUSPENDED', 'DEACTIVATED', 'REJECTED')",
            name="account_status_check",
        ),
        Index("uq_staff_email_lower", func.lower(official_email), unique=True),
    )


class AdminProfile(Base):
    """Administrator profile (SUPERIOR_ADMIN or DEPARTMENT_ADMIN)."""

    __tablename__ = "admin_profiles"

    admin_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("staff_accounts.staff_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    admin_type: Mapped[str] = mapped_column(String(30), nullable=False)
    department_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("departments.department_id", name="fk_admin_department", ondelete="RESTRICT"),
        nullable=True,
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

    staff: Mapped["StaffAccount"] = relationship(back_populates="admin_profile")
    department: Mapped["Department | None"] = relationship(back_populates="admins")

    __table_args__ = (
        CheckConstraint(
            "admin_type IN ('SUPERIOR_ADMIN', 'DEPARTMENT_ADMIN')",
            name="admin_type_check",
        ),
        CheckConstraint(
            "(admin_type = 'SUPERIOR_ADMIN' AND department_id IS NULL) "
            "OR (admin_type = 'DEPARTMENT_ADMIN' AND department_id IS NOT NULL)",
            name="chk_admin_department",
        ),
        Index("idx_admin_profiles_department", department_id),
        Index(
            "uq_single_active_superior_admin",
            admin_type,
            unique=True,
            postgresql_where=text("admin_type = 'SUPERIOR_ADMIN' AND is_active = true"),
        ),
    )
