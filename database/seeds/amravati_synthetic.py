"""Idempotent synthetic Amravati district development seed script.

IMPORTANT:
- All records created by this script are SYNTHETIC DEVELOPMENT DATA.
- Never run against production, and never run against incursion_dev without explicit approval.
- Passwords must be provided via INCURSION_DEV_SEED_PASSWORD (never hardcoded).
"""

import os
from uuid import UUID

from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    AdminProfile,
    CitizenAccount,
    Department,
    Designation,
    District,
    Grievance,
    GrievanceCategory,
    Institution,
    OfficerCategory,
    OfficerProfile,
    SlaPolicy,
    StaffAccount,
    StaffReportingLine,
)

_PH = PasswordHasher()


def seed_amravati_synthetic(session: Session, raw_password: str | None = None) -> dict[str, UUID]:
    """Seed synthetic Amravati district reference, staff, citizen, and sample grievance data."""
    password = raw_password or os.getenv("INCURSION_DEV_SEED_PASSWORD")
    if not password or len(password) < 8:
        raise RuntimeError(
            "INCURSION_DEV_SEED_PASSWORD (min 8 chars) must be set to seed synthetic accounts."
        )
    pw_hash = _PH.hash(password)

    # 1. District (Synthetic Amravati)
    district = session.scalar(select(District).where(District.district_code == "AMR-SYN"))
    if district is None:
        district = District(
            district_name="Amravati (Synthetic Dev)",
            district_code="AMR-SYN",
            state_name="Maharashtra",
            status="ACTIVE",
        )
        session.add(district)
        session.flush()

    # 2. Departments (Synthetic)
    pwd_dept = session.scalar(
        select(Department).where(
            Department.district_id == district.district_id,
            Department.department_code == "PWD-SYN",
        )
    )
    if pwd_dept is None:
        pwd_dept = Department(
            district_id=district.district_id,
            department_name="Public Works Department (Synthetic)",
            department_code="PWD-SYN",
            description="Synthetic development department for civic infrastructure grievances.",
            status="ACTIVE",
        )
        session.add(pwd_dept)

    water_dept = session.scalar(
        select(Department).where(
            Department.district_id == district.district_id,
            Department.department_code == "WTR-SYN",
        )
    )
    if water_dept is None:
        water_dept = Department(
            district_id=district.district_id,
            department_name="Water & Sanitation (Synthetic)",
            department_code="WTR-SYN",
            description="Synthetic development department for water supply and drainage.",
            status="ACTIVE",
        )
        session.add(water_dept)
    session.flush()

    # 3. Institutions (Multiple per department)
    inst_1 = session.scalar(
        select(Institution).where(
            Institution.department_id == pwd_dept.department_id,
            Institution.institution_code == "PWD-ZONE1-SYN",
        )
    )
    if inst_1 is None:
        inst_1 = Institution(
            department_id=pwd_dept.department_id,
            institution_name="Amravati Central Zone Office (Synthetic)",
            institution_code="PWD-ZONE1-SYN",
            institution_type="ZONAL_OFFICE",
            address="Synthetic Campus, Camp Road, Amravati",
            status="ACTIVE",
        )
        session.add(inst_1)

    inst_2 = session.scalar(
        select(Institution).where(
            Institution.department_id == pwd_dept.department_id,
            Institution.institution_code == "PWD-ZONE2-SYN",
        )
    )
    if inst_2 is None:
        inst_2 = Institution(
            department_id=pwd_dept.department_id,
            institution_name="Amravati East Sub-Division (Synthetic)",
            institution_code="PWD-ZONE2-SYN",
            institution_type="SUB_DIVISION",
            address="Synthetic Sub-Division, Rajapeth, Amravati",
            status="ACTIVE",
        )
        session.add(inst_2)
    session.flush()

    # 4. Designations (Multi-level hierarchy)
    desig_field = session.scalar(
        select(Designation).where(
            Designation.department_id == pwd_dept.department_id,
            Designation.designation_name == "Junior Engineer (Synthetic)",
        )
    )
    if desig_field is None:
        desig_field = Designation(
            department_id=pwd_dept.department_id,
            designation_name="Junior Engineer (Synthetic)",
            hierarchy_level=1,
            status="ACTIVE",
        )
        session.add(desig_field)

    desig_sup = session.scalar(
        select(Designation).where(
            Designation.department_id == pwd_dept.department_id,
            Designation.designation_name == "Executive Engineer (Synthetic)",
        )
    )
    if desig_sup is None:
        desig_sup = Designation(
            department_id=pwd_dept.department_id,
            designation_name="Executive Engineer (Synthetic)",
            hierarchy_level=2,
            status="ACTIVE",
        )
        session.add(desig_sup)
    session.flush()

    # 5. Categories
    cat_roads = session.scalar(
        select(GrievanceCategory).where(
            GrievanceCategory.department_id == pwd_dept.department_id,
            GrievanceCategory.category_name == "Road Maintenance (Synthetic)",
        )
    )
    if cat_roads is None:
        cat_roads = GrievanceCategory(
            department_id=pwd_dept.department_id,
            category_name="Road Maintenance (Synthetic)",
            default_sla_hours=48,
            status="ACTIVE",
        )
        session.add(cat_roads)
    session.flush()

    # 6. Single Active Superior Admin (Synthetic)
    sup_admin_staff = session.scalar(
        select(StaffAccount).where(StaffAccount.employee_id == "SYN-SUP-001")
    )
    if sup_admin_staff is None:
        sup_admin_staff = StaffAccount(
            employee_id="SYN-SUP-001",
            full_name="Synthetic Superior Admin",
            official_email="superior.admin.synthetic@incursion.local",
            mobile_number="9000000001",
            password_hash=pw_hash,
            role="ADMIN",
            account_status="ACTIVE",
        )
        session.add(sup_admin_staff)
        session.flush()
        session.add(
            AdminProfile(
                admin_id=sup_admin_staff.staff_id,
                admin_type="SUPERIOR_ADMIN",
                department_id=None,
                is_active=True,
            )
        )

    # 7. Department Admin (Synthetic)
    dept_admin_staff = session.scalar(
        select(StaffAccount).where(StaffAccount.employee_id == "SYN-DADM-001")
    )
    if dept_admin_staff is None:
        dept_admin_staff = StaffAccount(
            employee_id="SYN-DADM-001",
            full_name="Synthetic PWD Dept Admin",
            official_email="pwd.admin.synthetic@incursion.local",
            mobile_number="9000000002",
            password_hash=pw_hash,
            role="ADMIN",
            account_status="ACTIVE",
        )
        session.add(dept_admin_staff)
        session.flush()
        session.add(
            AdminProfile(
                admin_id=dept_admin_staff.staff_id,
                admin_type="DEPARTMENT_ADMIN",
                department_id=pwd_dept.department_id,
                is_active=True,
            )
        )

    # 8. Two Verified Officers + Reporting Line (Synthetic)
    sup_officer_staff = session.scalar(
        select(StaffAccount).where(StaffAccount.employee_id == "SYN-OFF-001")
    )
    if sup_officer_staff is None:
        sup_officer_staff = StaffAccount(
            employee_id="SYN-OFF-001",
            full_name="Synthetic Supervisor Officer",
            official_email="supervisor.pwd.synthetic@incursion.local",
            mobile_number="9000000003",
            password_hash=pw_hash,
            role="OFFICER",
            account_status="ACTIVE",
        )
        session.add(sup_officer_staff)
        session.flush()
        session.add(
            OfficerProfile(
                officer_id=sup_officer_staff.staff_id,
                department_id=pwd_dept.department_id,
                institution_id=inst_1.institution_id,
                designation_id=desig_sup.designation_id,
                verification_status="VERIFIED",
            )
        )

    field_officer_staff = session.scalar(
        select(StaffAccount).where(StaffAccount.employee_id == "SYN-OFF-002")
    )
    if field_officer_staff is None:
        field_officer_staff = StaffAccount(
            employee_id="SYN-OFF-002",
            full_name="Synthetic Field Officer",
            official_email="field.pwd.synthetic@incursion.local",
            mobile_number="9000000004",
            password_hash=pw_hash,
            role="OFFICER",
            account_status="ACTIVE",
        )
        session.add(field_officer_staff)
        session.flush()
        session.add(
            OfficerProfile(
                officer_id=field_officer_staff.staff_id,
                department_id=pwd_dept.department_id,
                institution_id=inst_2.institution_id,
                designation_id=desig_field.designation_id,
                verification_status="VERIFIED",
            )
        )
        session.flush()
        session.add(
            OfficerCategory(
                officer_id=field_officer_staff.staff_id,
                category_id=cat_roads.category_id,
                assigned_by=dept_admin_staff.staff_id,
            )
        )
        session.add(
            StaffReportingLine(
                subordinate_officer_id=field_officer_staff.staff_id,
                supervisor_officer_id=sup_officer_staff.staff_id,
                is_active=True,
                assigned_by=dept_admin_staff.staff_id,
            )
        )

    # 9. Synthetic Citizen & Sample Grievance
    citizen = session.scalar(
        select(CitizenAccount).where(CitizenAccount.email == "citizen.synthetic@incursion.local")
    )
    if citizen is None:
        citizen = CitizenAccount(
            full_name="Synthetic Citizen One",
            email="citizen.synthetic@incursion.local",
            password_hash=pw_hash,
            account_status="ACTIVE",
        )
        session.add(citizen)
        session.flush()

    sample_grievance = session.scalar(
        select(Grievance).where(
            Grievance.citizen_id == citizen.citizen_id,
            Grievance.subject == "[SYNTHETIC] Streetlight & Road Repair Sample",
        )
    )
    if sample_grievance is None:
        sample_grievance = Grievance(
            citizen_id=citizen.citizen_id,
            department_id=pwd_dept.department_id,
            category_id=cat_roads.category_id,
            subject="[SYNTHETIC] Streetlight & Road Repair Sample",
            description="Synthetic development grievance record for Amravati district testing.",
            district_id=district.district_id,
            location_details="Synthetic Ward 12, Amravati",
            priority="NORMAL",
        )
        session.add(sample_grievance)

    # 10. Default Synthetic SLA Policy
    default_sla = session.scalar(
        select(SlaPolicy).where(
            SlaPolicy.department_id == pwd_dept.department_id,
            SlaPolicy.category_id == cat_roads.category_id,
            SlaPolicy.is_active.is_(True),
        )
    )
    if default_sla is None:
        default_sla = SlaPolicy(
            department_id=pwd_dept.department_id,
            category_id=cat_roads.category_id,
            priority=None,
            response_hours=12,
            resolution_hours=48,
            escalation_warning_hours=36,
            is_active=True,
        )
        session.add(default_sla)

    session.flush()
    return {
        "district_id": district.district_id,
        "department_id": pwd_dept.department_id,
        "category_id": cat_roads.category_id,
        "superior_admin_id": sup_admin_staff.staff_id,
        "department_admin_id": dept_admin_staff.staff_id,
        "supervisor_officer_id": sup_officer_staff.staff_id,
        "field_officer_id": field_officer_staff.staff_id,
        "citizen_id": citizen.citizen_id,
        "grievance_id": sample_grievance.grievance_id,
    }
