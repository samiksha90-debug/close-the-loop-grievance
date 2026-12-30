"""Evidence authorization, SHA-256 checksums, retention, and append-only hash-chained audit logs.

Revision ID: 0004_evidence_audit_hardening
Revises: 0003_hierarchy_concurrency_hardening
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_evidence_audit_hardening"
down_revision: str | Sequence[str] | None = "0003_hierarchy_concurrency_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        -- 1. Evidence metadata & uploader authorization
        ALTER TABLE public.grievance_evidence
        ADD COLUMN IF NOT EXISTS sha256_checksum CHAR(64),
        ADD COLUMN IF NOT EXISTS retention_until TIMESTAMPTZ,
        ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

        CREATE OR REPLACE FUNCTION public.validate_evidence_uploader()
        RETURNS TRIGGER AS $$
        DECLARE
            v_grievance_citizen UUID;
            v_grievance_dept UUID;
            v_staff_role VARCHAR(20);
            v_staff_status VARCHAR(30);
            v_admin_type VARCHAR(30);
            v_admin_dept UUID;
            v_officer_dept UUID;
            v_officer_verified VARCHAR(30);
        BEGIN
            SELECT citizen_id, department_id
            INTO v_grievance_citizen, v_grievance_dept
            FROM public.grievances
            WHERE grievance_id = NEW.grievance_id;

            IF NEW.uploaded_by_citizen IS NOT NULL THEN
                IF NEW.uploaded_by_citizen IS DISTINCT FROM v_grievance_citizen THEN
                    RAISE EXCEPTION 'Citizen uploader must own the grievance';
                END IF;
            ELSIF NEW.uploaded_by_staff IS NOT NULL THEN
                SELECT role, account_status
                INTO v_staff_role, v_staff_status
                FROM public.staff_accounts
                WHERE staff_id = NEW.uploaded_by_staff;

                IF v_staff_status IS DISTINCT FROM 'ACTIVE' THEN
                    RAISE EXCEPTION 'Staff uploader must be ACTIVE';
                END IF;

                IF v_staff_role = 'ADMIN' THEN
                    SELECT admin_type, department_id
                    INTO v_admin_type, v_admin_dept
                    FROM public.admin_profiles
                    WHERE admin_id = NEW.uploaded_by_staff AND is_active = TRUE;

                    IF NOT FOUND OR (v_admin_type = 'DEPARTMENT_ADMIN' AND v_admin_dept IS DISTINCT FROM v_grievance_dept) THEN
                        RAISE EXCEPTION 'Admin uploader not authorized for this grievance department';
                    END IF;
                ELSIF v_staff_role = 'OFFICER' THEN
                    SELECT department_id, verification_status
                    INTO v_officer_dept, v_officer_verified
                    FROM public.officer_profiles
                    WHERE officer_id = NEW.uploaded_by_staff;

                    IF v_officer_verified IS DISTINCT FROM 'VERIFIED' OR v_officer_dept IS DISTINCT FROM v_grievance_dept THEN
                        RAISE EXCEPTION 'Officer uploader must be verified and belong to grievance department';
                    END IF;
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_validate_evidence_uploader
        BEFORE INSERT ON public.grievance_evidence
        FOR EACH ROW EXECUTE FUNCTION public.validate_evidence_uploader();

        -- 2. Append-only protection function
        CREATE OR REPLACE FUNCTION public.prevent_audit_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Table % is append-only; % operations are prohibited', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;

        -- 3. Grievance status history system actor & append-only
        ALTER TABLE public.grievance_status_history
        ADD COLUMN IF NOT EXISTS changed_by_system BOOLEAN NOT NULL DEFAULT FALSE;

        ALTER TABLE public.grievance_status_history
        DROP CONSTRAINT IF EXISTS grievance_status_history_check;

        ALTER TABLE public.grievance_status_history
        ADD CONSTRAINT grievance_status_history_actor_check CHECK (
            (changed_by_citizen IS NOT NULL AND changed_by_staff IS NULL AND changed_by_system = FALSE)
            OR (changed_by_citizen IS NULL AND changed_by_staff IS NOT NULL AND changed_by_system = FALSE)
            OR (changed_by_citizen IS NULL AND changed_by_staff IS NULL AND changed_by_system = TRUE)
        );

        CREATE TRIGGER trg_grievance_status_history_immutable
        BEFORE UPDATE OR DELETE ON public.grievance_status_history
        FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_mutation();

        -- 4. Audit logs system actor, hash chain, and append-only protection
        ALTER TABLE public.audit_logs
        ADD COLUMN IF NOT EXISTS actor_type VARCHAR(20) NOT NULL DEFAULT 'STAFF',
        ADD COLUMN IF NOT EXISTS prev_hash CHAR(64),
        ADD COLUMN IF NOT EXISTS record_hash CHAR(64);

        ALTER TABLE public.audit_logs
        DROP CONSTRAINT IF EXISTS audit_logs_check;

        ALTER TABLE public.audit_logs
        ADD CONSTRAINT audit_logs_actor_type_check CHECK (actor_type IN ('CITIZEN', 'STAFF', 'SYSTEM')),
        ADD CONSTRAINT audit_logs_actor_check CHECK (
            (actor_type = 'CITIZEN' AND actor_citizen_id IS NOT NULL AND actor_staff_id IS NULL)
            OR (actor_type = 'STAFF' AND actor_citizen_id IS NULL AND actor_staff_id IS NOT NULL)
            OR (actor_type = 'SYSTEM' AND actor_citizen_id IS NULL AND actor_staff_id IS NULL)
        );

        CREATE OR REPLACE FUNCTION public.compute_audit_hash()
        RETURNS TRIGGER AS $$
        DECLARE
            v_prev_hash CHAR(64);
            v_payload TEXT;
        BEGIN
            PERFORM pg_advisory_xact_lock(hashtext('public.audit_logs_chain'));

            SELECT record_hash INTO v_prev_hash
            FROM public.audit_logs
            ORDER BY created_at DESC, audit_id DESC
            LIMIT 1;

            NEW.prev_hash := COALESCE(v_prev_hash, repeat('0', 64));
            v_payload := concat_ws(
                '|',
                NEW.prev_hash,
                NEW.audit_id::text,
                NEW.actor_type,
                COALESCE(NEW.actor_citizen_id::text, ''),
                COALESCE(NEW.actor_staff_id::text, ''),
                NEW.action,
                NEW.entity_type,
                COALESCE(NEW.entity_id::text, ''),
                COALESCE(NEW.new_values::text, ''),
                NEW.created_at::text
            );
            NEW.record_hash := encode(sha256(convert_to(v_payload, 'UTF8')), 'hex');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_compute_audit_hash
        BEFORE INSERT ON public.audit_logs
        FOR EACH ROW EXECUTE FUNCTION public.compute_audit_hash();

        CREATE TRIGGER trg_audit_logs_immutable
        BEFORE UPDATE OR DELETE ON public.audit_logs
        FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON public.audit_logs;
        DROP TRIGGER IF EXISTS trg_compute_audit_hash ON public.audit_logs;
        DROP FUNCTION IF EXISTS public.compute_audit_hash();
        ALTER TABLE public.audit_logs DROP CONSTRAINT IF EXISTS audit_logs_actor_check;
        ALTER TABLE public.audit_logs DROP CONSTRAINT IF EXISTS audit_logs_actor_type_check;
        ALTER TABLE public.audit_logs DROP COLUMN IF EXISTS record_hash, DROP COLUMN IF EXISTS prev_hash, DROP COLUMN IF EXISTS actor_type;

        DROP TRIGGER IF EXISTS trg_grievance_status_history_immutable ON public.grievance_status_history;
        ALTER TABLE public.grievance_status_history DROP CONSTRAINT IF EXISTS grievance_status_history_actor_check;
        ALTER TABLE public.grievance_status_history DROP COLUMN IF EXISTS changed_by_system;
        DROP FUNCTION IF EXISTS public.prevent_audit_mutation();

        DROP TRIGGER IF EXISTS trg_validate_evidence_uploader ON public.grievance_evidence;
        DROP FUNCTION IF EXISTS public.validate_evidence_uploader();
        ALTER TABLE public.grievance_evidence DROP COLUMN IF EXISTS deleted_at, DROP COLUMN IF EXISTS retention_until, DROP COLUMN IF EXISTS sha256_checksum;
        """
    )
