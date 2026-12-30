"""District, department, and category lookup and consistency resolution."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.exceptions import NotFoundError, ValidationError
from database.models import Department, District, GrievanceCategory


def resolve_grievance_classification(
    session: Session,
    *,
    district_id: UUID,
    department_id: UUID,
    category_id: UUID,
) -> tuple[District, Department, GrievanceCategory]:
    """Verify district, department, and category exist, are active, and align."""
    district = session.get(District, district_id)
    if district is None or district.status != "ACTIVE":
        raise NotFoundError("Active district not found.")

    department = session.get(Department, department_id)
    if department is None or department.status != "ACTIVE":
        raise NotFoundError("Active department not found.")
    if department.district_id != district.district_id:
        raise ValidationError("Selected department does not belong to the selected district.")

    category = session.get(GrievanceCategory, category_id)
    if category is None or category.status != "ACTIVE":
        raise NotFoundError("Active grievance category not found.")
    if category.department_id != department.department_id:
        raise ValidationError("Selected category does not belong to the selected department.")

    return district, department, category


def list_active_districts(session: Session) -> list[District]:
    return list(
        session.scalars(
            select(District).where(District.status == "ACTIVE").order_by(District.district_name)
        ).all()
    )


def list_active_departments(
    session: Session, *, district_id: UUID | None = None
) -> list[Department]:
    stmt = select(Department).where(Department.status == "ACTIVE")
    if district_id is not None:
        stmt = stmt.where(Department.district_id == district_id)
    return list(session.scalars(stmt.order_by(Department.department_name)).all())


def list_active_categories(
    session: Session, *, department_id: UUID | None = None
) -> list[GrievanceCategory]:
    stmt = select(GrievanceCategory).where(GrievanceCategory.status == "ACTIVE")
    if department_id is not None:
        stmt = stmt.where(GrievanceCategory.department_id == department_id)
    return list(session.scalars(stmt.order_by(GrievanceCategory.category_name)).all())
