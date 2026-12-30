"""Workflow and security fixes for grievance lifecycle and actor validation.

Revision ID: 0002_workflow_security_fixes
Revises: 0001_baseline
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_workflow_security_fixes"
down_revision: str | Sequence[str] | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        -- 1. General updated_at trigger on grievances
        CREATE TRIGGER trg_grievances_updated_at
        BEFORE UPDATE ON public.grievances
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        -- 2. Validate grievance district matches department district
        CREATE OR REPLACE FUNCTION public.validate_grievance_district_department()
        RETURNS TRIGGER AS $$
        DECLARE
            v_dept_district UUID;
        BEGIN
            SELECT district_id INTO v_dept_district
            FROM public.departments
            WHERE department_id = NEW.department_id;

            IF v_dept_district IS DISTINCT FROM NEW.district_id THEN
                RAISE EXCEPTION 'Grievance district must match department district';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_validate_grievance_district_department
        BEFORE INSERT OR UPDATE OF district_id, department_id ON public.grievances
        FOR EACH ROW EXECUTE FUNCTION public.validate_grievance_district_department();

        -- 3. Validate assignment lifecycle and assigner authorization
        CREATE OR REPLACE FUNCTION public.validate_grievance_assignment_lifecycle()
        RETURNS TRIGGER AS $$
        DECLARE
            v_grievance_status VARCHAR(30);
            v_grievance_dept UUID;
            v_staff_role VARCHAR(20);
            v_staff_status VARCHAR(30);
            v_admin_type VARCHAR(30);
            v_admin_dept UUID;
            v_officer_dept UUID;
            v_officer_verified VARCHAR(30);
        BEGIN
            IF NEW.is_active = TRUE THEN
                SELECT status, department_id
                INTO v_grievance_status, v_grievance_dept
                FROM public.grievances
                WHERE grievance_id = NEW.grievance_id
                FOR UPDATE;

                IF v_grievance_status IN ('CLOSED', 'REJECTED') THEN
                    RAISE EXCEPTION 'Cannot assign officer to a % grievance', v_grievance_status;
                END IF;

                SELECT role, account_status
                INTO v_staff_role, v_staff_status
                FROM public.staff_accounts
                WHERE staff_id = NEW.assigned_by;

                IF v_staff_status IS DISTINCT FROM 'ACTIVE' THEN
                    RAISE EXCEPTION 'Assigning staff account must be ACTIVE';
                END IF;

                IF v_staff_role = 'ADMIN' THEN
                    SELECT admin_type, department_id
                    INTO v_admin_type, v_admin_dept
                    FROM public.admin_profiles
                    WHERE admin_id = NEW.assigned_by AND is_active = TRUE;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION 'Assigning admin profile must be active';
                    END IF;

                    IF v_admin_type = 'DEPARTMENT_ADMIN' AND v_admin_dept IS DISTINCT FROM v_grievance_dept THEN
                        RAISE EXCEPTION 'Department Admin can only assign grievances in their own department';
                    END IF;
                ELSIF v_staff_role = 'OFFICER' THEN
                    SELECT department_id, verification_status
                    INTO v_officer_dept, v_officer_verified
                    FROM public.officer_profiles
                    WHERE officer_id = NEW.assigned_by;

                    IF v_officer_verified IS DISTINCT FROM 'VERIFIED'
                       OR v_officer_dept IS DISTINCT FROM v_grievance_dept THEN
                        RAISE EXCEPTION 'Assigning officer must be verified and belong to grievance department';
                    END IF;
                ELSE
                    RAISE EXCEPTION 'Invalid assigner role';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_validate_grievance_assignment_lifecycle
        BEFORE INSERT OR UPDATE OF grievance_id, assigned_by, is_active
        ON public.grievance_assignments
        FOR EACH ROW EXECUTE FUNCTION public.validate_grievance_assignment_lifecycle();

        -- 4. Harden grievance state machine
        CREATE OR REPLACE FUNCTION public.validate_grievance_status_transition()
        RETURNS TRIGGER AS $$
        DECLARE
            v_has_active_assignment BOOLEAN;
        BEGIN
            IF NEW.status = OLD.status THEN
                RETURN NEW;
            END IF;

            IF OLD.status = 'SUBMITTED'
               AND NEW.status NOT IN ('UNDER_REVIEW', 'REJECTED') THEN
                RAISE EXCEPTION 'Invalid transition from SUBMITTED to %', NEW.status;
            END IF;

            IF OLD.status = 'UNDER_REVIEW'
               AND NEW.status NOT IN ('IN_PROGRESS', 'REJECTED') THEN
                RAISE EXCEPTION 'Invalid transition from UNDER_REVIEW to %', NEW.status;
            END IF;

            IF OLD.status = 'IN_PROGRESS'
               AND NEW.status NOT IN ('RESOLUTION_SUBMITTED', 'REJECTED') THEN
                RAISE EXCEPTION 'Invalid transition from IN_PROGRESS to %', NEW.status;
            END IF;

            IF OLD.status = 'RESOLUTION_SUBMITTED'
               AND NEW.status NOT IN ('CLOSED', 'DISPUTED') THEN
                RAISE EXCEPTION 'Invalid transition from RESOLUTION_SUBMITTED to %', NEW.status;
            END IF;

            IF OLD.status = 'DISPUTED'
               AND NEW.status NOT IN ('IN_PROGRESS', 'RESOLUTION_SUBMITTED') THEN
                RAISE EXCEPTION 'Invalid transition from DISPUTED to %', NEW.status;
            END IF;

            IF OLD.status IN ('CLOSED', 'REJECTED') THEN
                RAISE EXCEPTION 'Cannot change a grievance from terminal status %', OLD.status;
            END IF;

            -- Require active officer assignment before moving to IN_PROGRESS
            IF NEW.status = 'IN_PROGRESS' THEN
                SELECT EXISTS (
                    SELECT 1 FROM public.grievance_assignments
                    WHERE grievance_id = NEW.grievance_id AND is_active = TRUE
                ) INTO v_has_active_assignment;

                IF NOT v_has_active_assignment THEN
                    RAISE EXCEPTION 'Grievance requires an active officer assignment before moving to IN_PROGRESS';
                END IF;
            END IF;

            -- Prevent direct bypass of citizen resolution acceptance/dispute
            IF NEW.status IN ('CLOSED', 'DISPUTED')
               AND current_setting('app.internal_resolution_sync', TRUE) IS DISTINCT FROM 'true' THEN
                RAISE EXCEPTION 'Status % can only be applied via citizen resolution response', NEW.status;
            END IF;

            -- Prevent moving to RESOLUTION_SUBMITTED without a resolution submission
            IF NEW.status = 'RESOLUTION_SUBMITTED'
               AND current_setting('app.internal_resolution_submit', TRUE) IS DISTINCT FROM 'true' THEN
                RAISE EXCEPTION 'Status RESOLUTION_SUBMITTED can only be applied by inserting a grievance resolution';
            END IF;

            NEW.updated_at = NOW();

            IF NEW.status = 'CLOSED' THEN
                NEW.closed_at = NOW();
            ELSE
                NEW.closed_at = NULL;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 5. Auto-transition grievance to RESOLUTION_SUBMITTED on resolution insert
        CREATE OR REPLACE FUNCTION public.apply_resolution_submission()
        RETURNS TRIGGER AS $$
        BEGIN
            PERFORM set_config('app.internal_resolution_submit', 'true', true);
            UPDATE public.grievances
            SET status = 'RESOLUTION_SUBMITTED'
            WHERE grievance_id = NEW.grievance_id;
            PERFORM set_config('app.internal_resolution_submit', 'false', true);
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_apply_resolution_submission
        AFTER INSERT ON public.grievance_resolutions
        FOR EACH ROW EXECUTE FUNCTION public.apply_resolution_submission();

        -- 6. Mark internal resolution sync in apply_citizen_resolution_response
        CREATE OR REPLACE FUNCTION public.apply_citizen_resolution_response()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.citizen_response IS DISTINCT FROM OLD.citizen_response THEN
                PERFORM set_config('app.internal_resolution_sync', 'true', true);
                UPDATE public.grievances
                SET status = CASE
                    WHEN NEW.citizen_response = 'ACCEPTED' THEN 'CLOSED'
                    WHEN NEW.citizen_response = 'DISPUTED' THEN 'DISPUTED'
                END
                WHERE grievance_id = NEW.grievance_id;
                PERFORM set_config('app.internal_resolution_sync', 'false', true);
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 7. Verify actor existence, active status, and role in status history trigger
        CREATE OR REPLACE FUNCTION public.record_grievance_status_change()
        RETURNS TRIGGER AS $$
        DECLARE
            v_citizen_id UUID;
            v_staff_id UUID;
            v_status VARCHAR(30);
        BEGIN
            IF NEW.status IS DISTINCT FROM OLD.status THEN
                v_citizen_id := NULLIF(current_setting('app.actor_citizen_id', TRUE), '')::UUID;
                v_staff_id := NULLIF(current_setting('app.actor_staff_id', TRUE), '')::UUID;

                IF (v_citizen_id IS NULL AND v_staff_id IS NULL)
                   OR (v_citizen_id IS NOT NULL AND v_staff_id IS NOT NULL) THEN
                    RAISE EXCEPTION 'Exactly one actor identity must be set before changing grievance status';
                END IF;

                IF v_citizen_id IS NOT NULL THEN
                    SELECT account_status INTO v_status
                    FROM public.citizen_accounts
                    WHERE citizen_id = v_citizen_id;

                    IF NOT FOUND OR v_status <> 'ACTIVE' THEN
                        RAISE EXCEPTION 'Citizen actor must exist and be ACTIVE';
                    END IF;

                    IF v_citizen_id IS DISTINCT FROM NEW.citizen_id THEN
                        RAISE EXCEPTION 'Citizen actor must own the grievance';
                    END IF;

                    IF NEW.status NOT IN ('CLOSED', 'DISPUTED') THEN
                        RAISE EXCEPTION 'Citizens cannot transition grievances to %', NEW.status;
                    END IF;
                END IF;

                IF v_staff_id IS NOT NULL THEN
                    SELECT account_status INTO v_status
                    FROM public.staff_accounts
                    WHERE staff_id = v_staff_id;

                    IF NOT FOUND OR v_status <> 'ACTIVE' THEN
                        RAISE EXCEPTION 'Staff actor must exist and be ACTIVE';
                    END IF;
                END IF;

                INSERT INTO public.grievance_status_history (
                    grievance_id,
                    previous_status,
                    new_status,
                    changed_by_citizen,
                    changed_by_staff,
                    change_reason
                )
                VALUES (
                    NEW.grievance_id,
                    OLD.status,
                    NEW.status,
                    v_citizen_id,
                    v_staff_id,
                    'Automatic status history record'
                );
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        -- 8. Fix VARCHAR(20) -> VARCHAR(30) in 010 eligibility functions
        CREATE OR REPLACE FUNCTION public.validate_officer_assignment_eligibility()
        RETURNS TRIGGER AS $$
        DECLARE
            v_account_status VARCHAR(30);
            v_verification_status VARCHAR(30);
            v_role VARCHAR(20);
        BEGIN
            SELECT sa.account_status, sa.role, op.verification_status
            INTO v_account_status, v_role, v_verification_status
            FROM public.officer_profiles op
            JOIN public.staff_accounts sa ON sa.staff_id = op.officer_id
            WHERE op.officer_id = NEW.officer_id;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Officer profile does not exist';
            END IF;

            IF v_role <> 'OFFICER' OR v_account_status <> 'ACTIVE' OR v_verification_status <> 'VERIFIED' THEN
                RAISE EXCEPTION 'Only active, verified officer accounts can receive grievance assignments';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE OR REPLACE FUNCTION public.validate_resolution_officer_eligibility()
        RETURNS TRIGGER AS $$
        DECLARE
            v_account_status VARCHAR(30);
            v_verification_status VARCHAR(30);
        BEGIN
            SELECT sa.account_status, op.verification_status
            INTO v_account_status, v_verification_status
            FROM public.officer_profiles op
            JOIN public.staff_accounts sa ON sa.staff_id = op.officer_id
            WHERE op.officer_id = NEW.submitted_by;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Submitting officer profile does not exist';
            END IF;

            IF v_account_status <> 'ACTIVE' OR v_verification_status <> 'VERIFIED' THEN
                RAISE EXCEPTION 'Only active, verified officers can submit grievance resolutions';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_apply_resolution_submission ON public.grievance_resolutions;
        DROP FUNCTION IF EXISTS public.apply_resolution_submission();
        DROP TRIGGER IF EXISTS trg_validate_grievance_assignment_lifecycle ON public.grievance_assignments;
        DROP FUNCTION IF EXISTS public.validate_grievance_assignment_lifecycle();
        DROP TRIGGER IF EXISTS trg_validate_grievance_district_department ON public.grievances;
        DROP FUNCTION IF EXISTS public.validate_grievance_district_department();
        DROP TRIGGER IF EXISTS trg_grievances_updated_at ON public.grievances;
        """
    )
