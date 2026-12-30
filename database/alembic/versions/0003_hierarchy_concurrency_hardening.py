"""Hierarchy concurrency hardening, suspension cascades, and parent department guards.

Revision ID: 0003_hierarchy_concurrency_hardening
Revises: 0002_workflow_security_fixes
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_hierarchy_concurrency_hardening"
down_revision: str | Sequence[str] | None = "0002_workflow_security_fixes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        -- 1. Admin profiles updated_at & active status check
        ALTER TABLE public.admin_profiles
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

        CREATE TRIGGER trg_admin_profiles_updated_at
        BEFORE UPDATE ON public.admin_profiles
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        CREATE OR REPLACE FUNCTION public.validate_admin_profile()
        RETURNS TRIGGER AS $$
        DECLARE
            v_role VARCHAR(20);
            v_status VARCHAR(30);
        BEGIN
            SELECT role, account_status
            INTO v_role, v_status
            FROM public.staff_accounts
            WHERE staff_id = NEW.admin_id
            FOR SHARE;

            IF v_role IS DISTINCT FROM 'ADMIN' THEN
                RAISE EXCEPTION 'Admin profile requires staff role ADMIN';
            END IF;

            IF NEW.is_active = TRUE AND v_status IS DISTINCT FROM 'ACTIVE' THEN
                RAISE EXCEPTION 'Active admin profile requires an ACTIVE staff account';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 2. Staff reporting lines audit columns & active/date check
        ALTER TABLE public.staff_reporting_lines
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        ADD COLUMN IF NOT EXISTS assigned_by UUID REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT;

        CREATE TRIGGER trg_staff_reporting_lines_updated_at
        BEFORE UPDATE ON public.staff_reporting_lines
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        -- 3. Lock officer_profiles in deterministic order to prevent concurrent reporting cycles
        CREATE OR REPLACE FUNCTION public.validate_reporting_line()
        RETURNS TRIGGER AS $$
        DECLARE
            v_subordinate_department UUID;
            v_supervisor_department UUID;
        BEGIN
            IF NEW.is_active = TRUE THEN
                PERFORM 1
                FROM public.officer_profiles
                WHERE officer_id IN (NEW.subordinate_officer_id, NEW.supervisor_officer_id)
                ORDER BY officer_id
                FOR UPDATE;

                SELECT department_id INTO v_subordinate_department
                FROM public.officer_profiles
                WHERE officer_id = NEW.subordinate_officer_id;

                SELECT department_id INTO v_supervisor_department
                FROM public.officer_profiles
                WHERE officer_id = NEW.supervisor_officer_id;

                IF v_subordinate_department IS DISTINCT FROM v_supervisor_department THEN
                    RAISE EXCEPTION 'Supervisor and subordinate must belong to the same department';
                END IF;

                IF EXISTS (
                    WITH RECURSIVE reporting_chain(officer_id) AS (
                        SELECT NEW.supervisor_officer_id
                        UNION
                        SELECT srl.supervisor_officer_id
                        FROM public.staff_reporting_lines srl
                        JOIN reporting_chain rc ON srl.subordinate_officer_id = rc.officer_id
                        WHERE srl.is_active = TRUE
                          AND srl.reporting_line_id <> NEW.reporting_line_id
                    )
                    SELECT 1 FROM reporting_chain WHERE officer_id = NEW.subordinate_officer_id
                ) THEN
                    RAISE EXCEPTION 'Circular reporting relationship detected';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 4. Lock staff_accounts FOR SHARE during officer profile validation
        CREATE OR REPLACE FUNCTION public.validate_officer_profile()
        RETURNS TRIGGER AS $$
        DECLARE
            v_role VARCHAR(20);
            v_institution_department UUID;
            v_designation_department UUID;
        BEGIN
            SELECT role INTO v_role
            FROM public.staff_accounts
            WHERE staff_id = NEW.officer_id
            FOR SHARE;

            IF v_role IS DISTINCT FROM 'OFFICER' THEN
                RAISE EXCEPTION 'Officer profile requires staff role OFFICER';
            END IF;

            SELECT department_id INTO v_institution_department
            FROM public.institutions
            WHERE institution_id = NEW.institution_id;

            SELECT department_id INTO v_designation_department
            FROM public.designations
            WHERE designation_id = NEW.designation_id;

            IF v_institution_department IS DISTINCT FROM NEW.department_id THEN
                RAISE EXCEPTION 'Institution must belong to the officer department';
            END IF;

            IF v_designation_department IS DISTINCT FROM NEW.department_id THEN
                RAISE EXCEPTION 'Designation must belong to the officer department';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 5. Cascade deactivation when staff_accounts leaves ACTIVE status
        CREATE OR REPLACE FUNCTION public.guard_staff_account_changes()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.account_status = 'ACTIVE' AND NEW.account_status <> 'ACTIVE' THEN
                UPDATE public.grievance_assignments
                SET is_active = FALSE, unassigned_at = NOW()
                WHERE officer_id = NEW.staff_id AND is_active = TRUE;

                UPDATE public.staff_reporting_lines
                SET is_active = FALSE, effective_until = COALESCE(effective_until, CURRENT_DATE)
                WHERE (subordinate_officer_id = NEW.staff_id OR supervisor_officer_id = NEW.staff_id)
                  AND is_active = TRUE;

                UPDATE public.admin_profiles
                SET is_active = FALSE
                WHERE admin_id = NEW.staff_id AND is_active = TRUE;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_guard_staff_account_changes
        AFTER UPDATE OF account_status ON public.staff_accounts
        FOR EACH ROW EXECUTE FUNCTION public.guard_staff_account_changes();

        -- 6. Guard officer department transfer and verification revocation
        CREATE OR REPLACE FUNCTION public.guard_officer_profile_changes()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.department_id IS DISTINCT FROM OLD.department_id THEN
                IF EXISTS (
                    SELECT 1 FROM public.grievance_assignments
                    WHERE officer_id = NEW.officer_id AND is_active = TRUE
                ) THEN
                    RAISE EXCEPTION 'Cannot change officer department while active grievance assignments exist';
                END IF;

                IF EXISTS (
                    SELECT 1 FROM public.staff_reporting_lines
                    WHERE (subordinate_officer_id = NEW.officer_id OR supervisor_officer_id = NEW.officer_id)
                      AND is_active = TRUE
                ) THEN
                    RAISE EXCEPTION 'Cannot change officer department while active reporting lines exist';
                END IF;

                DELETE FROM public.officer_categories WHERE officer_id = NEW.officer_id;
            END IF;

            IF OLD.verification_status = 'VERIFIED' AND NEW.verification_status <> 'VERIFIED' THEN
                UPDATE public.grievance_assignments
                SET is_active = FALSE, unassigned_at = NOW()
                WHERE officer_id = NEW.officer_id AND is_active = TRUE;

                UPDATE public.staff_reporting_lines
                SET is_active = FALSE, effective_until = COALESCE(effective_until, CURRENT_DATE)
                WHERE (subordinate_officer_id = NEW.officer_id OR supervisor_officer_id = NEW.officer_id)
                  AND is_active = TRUE;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_guard_officer_profile_changes
        BEFORE UPDATE OF department_id, verification_status ON public.officer_profiles
        FOR EACH ROW EXECUTE FUNCTION public.guard_officer_profile_changes();

        -- 7. Prevent parent department drift on institutions, designations, categories
        CREATE OR REPLACE FUNCTION public.guard_parent_department_change()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.department_id IS DISTINCT FROM OLD.department_id THEN
                RAISE EXCEPTION 'Changing department_id on referenced % is prohibited', TG_TABLE_NAME;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_guard_institution_department
        BEFORE UPDATE OF department_id ON public.institutions
        FOR EACH ROW EXECUTE FUNCTION public.guard_parent_department_change();

        CREATE TRIGGER trg_guard_designation_department
        BEFORE UPDATE OF department_id ON public.designations
        FOR EACH ROW EXECUTE FUNCTION public.guard_parent_department_change();

        CREATE TRIGGER trg_guard_category_department
        BEFORE UPDATE OF department_id ON public.grievance_categories
        FOR EACH ROW EXECUTE FUNCTION public.guard_parent_department_change();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_guard_category_department ON public.grievance_categories;
        DROP TRIGGER IF EXISTS trg_guard_designation_department ON public.designations;
        DROP TRIGGER IF EXISTS trg_guard_institution_department ON public.institutions;
        DROP FUNCTION IF EXISTS public.guard_parent_department_change();
        DROP TRIGGER IF EXISTS trg_guard_officer_profile_changes ON public.officer_profiles;
        DROP FUNCTION IF EXISTS public.guard_officer_profile_changes();
        DROP TRIGGER IF EXISTS trg_guard_staff_account_changes ON public.staff_accounts;
        DROP FUNCTION IF EXISTS public.guard_staff_account_changes();
        DROP TRIGGER IF EXISTS trg_staff_reporting_lines_updated_at ON public.staff_reporting_lines;
        ALTER TABLE public.staff_reporting_lines DROP COLUMN IF EXISTS assigned_by, DROP COLUMN IF EXISTS updated_at;
        DROP TRIGGER IF EXISTS trg_admin_profiles_updated_at ON public.admin_profiles;
        ALTER TABLE public.admin_profiles DROP COLUMN IF EXISTS updated_at;
        """
    )
