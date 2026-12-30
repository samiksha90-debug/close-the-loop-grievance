"""Verified baseline matching live_schema_baseline.sql (17 tables, 17 functions, 24 triggers).

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-31
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "0001_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_BASELINE_SQL_PATH = (
    Path(__file__).resolve().parents[2] / "docs" / "live_schema_baseline.sql"
)


def _load_sanitized_baseline_sql() -> str:
    """Load live_schema_baseline.sql, stripping pg_dump psql meta-commands."""
    raw_lines = _BASELINE_SQL_PATH.read_text(encoding="utf-8").splitlines()
    filtered: list[str] = []
    for line in raw_lines:
        stripped = line.strip()
        if stripped.startswith("\\restrict ") or stripped.startswith("\\unrestrict "):
            continue
        if stripped.startswith("SELECT pg_catalog.set_config('search_path'"):
            continue
        filtered.append(line)
    return "\n".join(filtered)


def upgrade() -> None:
    """Apply the verified baseline schema on a fresh database."""
    sql = _load_sanitized_baseline_sql()
    op.execute(sql)


def downgrade() -> None:
    """Drop baseline objects in reverse dependency order (for disposable test DBs only)."""
    op.execute(
        """
        DROP TABLE IF EXISTS public.audit_logs CASCADE;
        DROP TABLE IF EXISTS public.grievance_status_history CASCADE;
        DROP TABLE IF EXISTS public.grievance_evidence CASCADE;
        DROP TABLE IF EXISTS public.grievance_resolutions CASCADE;
        DROP TABLE IF EXISTS public.grievance_assignments CASCADE;
        DROP TABLE IF EXISTS public.grievances CASCADE;
        DROP TABLE IF EXISTS public.officer_categories CASCADE;
        DROP TABLE IF EXISTS public.grievance_categories CASCADE;
        DROP TABLE IF EXISTS public.staff_reporting_lines CASCADE;
        DROP TABLE IF EXISTS public.officer_profiles CASCADE;
        DROP TABLE IF EXISTS public.designations CASCADE;
        DROP TABLE IF EXISTS public.institutions CASCADE;
        DROP TABLE IF EXISTS public.admin_profiles CASCADE;
        DROP TABLE IF EXISTS public.departments CASCADE;
        DROP TABLE IF EXISTS public.districts CASCADE;
        DROP TABLE IF EXISTS public.staff_accounts CASCADE;
        DROP TABLE IF EXISTS public.citizen_accounts CASCADE;

        DROP FUNCTION IF EXISTS public.validate_staff_role_change() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_resolution_submission() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_resolution_officer_eligibility() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_reporting_officer_eligibility() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_reporting_line() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_officer_profile() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_officer_category_department() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_officer_assignment_eligibility() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_grievance_status_transition() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_grievance_department_category() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_grievance_assignment_department() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_citizen_resolution_response() CASCADE;
        DROP FUNCTION IF EXISTS public.validate_admin_profile() CASCADE;
        DROP FUNCTION IF EXISTS public.set_updated_at() CASCADE;
        DROP FUNCTION IF EXISTS public.record_initial_grievance_status() CASCADE;
        DROP FUNCTION IF EXISTS public.record_grievance_status_change() CASCADE;
        DROP FUNCTION IF EXISTS public.apply_citizen_resolution_response() CASCADE;
        """
    )
