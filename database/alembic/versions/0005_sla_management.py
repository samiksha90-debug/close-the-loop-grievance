"""SLA policies, grievance SLA tracking, and escalation records.

Revision ID: 0005_sla_management
Revises: 0004_evidence_audit_hardening
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005_sla_management"
down_revision: str | Sequence[str] | None = "0004_evidence_audit_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE public.sla_policies (
            policy_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            department_id UUID REFERENCES public.departments(department_id) ON DELETE RESTRICT,
            category_id UUID REFERENCES public.grievance_categories(category_id) ON DELETE RESTRICT,
            priority VARCHAR(20) CHECK (priority IS NULL OR priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')),
            response_hours INTEGER NOT NULL CHECK (response_hours > 0),
            resolution_hours INTEGER NOT NULL CHECK (resolution_hours > 0),
            escalation_warning_hours INTEGER NOT NULL CHECK (escalation_warning_hours > 0),
            use_working_days BOOLEAN NOT NULL DEFAULT FALSE,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE UNIQUE INDEX uq_active_sla_policy_scope
        ON public.sla_policies (
            COALESCE(department_id, '00000000-0000-0000-0000-000000000000'::uuid),
            COALESCE(category_id, '00000000-0000-0000-0000-000000000000'::uuid),
            COALESCE(priority, '')
        )
        WHERE is_active = TRUE;

        CREATE TRIGGER trg_sla_policies_updated_at
        BEFORE UPDATE ON public.sla_policies
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        CREATE TABLE public.grievance_sla_tracking (
            sla_tracking_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            grievance_id UUID NOT NULL UNIQUE REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT,
            policy_id UUID NOT NULL REFERENCES public.sla_policies(policy_id) ON DELETE RESTRICT,
            started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            due_at TIMESTAMPTZ NOT NULL,
            paused_at TIMESTAMPTZ,
            total_paused_seconds BIGINT NOT NULL DEFAULT 0 CHECK (total_paused_seconds >= 0),
            breached_at TIMESTAMPTZ,
            is_breached BOOLEAN NOT NULL DEFAULT FALSE,
            completed_at TIMESTAMPTZ,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX idx_sla_tracking_active_due
        ON public.grievance_sla_tracking (due_at)
        WHERE completed_at IS NULL AND paused_at IS NULL AND is_breached = FALSE;

        CREATE TRIGGER trg_grievance_sla_tracking_updated_at
        BEFORE UPDATE ON public.grievance_sla_tracking
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        CREATE TABLE public.sla_escalations (
            escalation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            grievance_id UUID NOT NULL REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT,
            sla_tracking_id UUID NOT NULL REFERENCES public.grievance_sla_tracking(sla_tracking_id) ON DELETE RESTRICT,
            escalation_level INTEGER NOT NULL CHECK (escalation_level > 0),
            escalated_to_staff_id UUID NOT NULL REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT,
            reason TEXT NOT NULL CHECK (LENGTH(TRIM(reason)) > 0),
            escalated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_grievance_escalation_level UNIQUE (grievance_id, escalation_level)
        );

        CREATE INDEX idx_sla_escalations_staff
        ON public.sla_escalations (escalated_to_staff_id, escalated_at DESC);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS public.sla_escalations CASCADE;
        DROP TABLE IF EXISTS public.grievance_sla_tracking CASCADE;
        DROP TABLE IF EXISTS public.sla_policies CASCADE;
        """
    )
