"""Notification inbox, outbound delivery retry tracking, and user preferences.

Revision ID: 0006_notifications
Revises: 0005_sla_management
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_notifications"
down_revision: str | Sequence[str] | None = "0005_sla_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE public.notifications (
            notification_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            recipient_citizen_id UUID REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT,
            recipient_staff_id UUID REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT,
            grievance_id UUID REFERENCES public.grievances(grievance_id) ON DELETE RESTRICT,
            event_type VARCHAR(50) NOT NULL,
            title VARCHAR(200) NOT NULL,
            message TEXT NOT NULL,
            is_read BOOLEAN NOT NULL DEFAULT FALSE,
            read_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_notifications_recipient CHECK (
                (recipient_citizen_id IS NOT NULL AND recipient_staff_id IS NULL)
                OR (recipient_citizen_id IS NULL AND recipient_staff_id IS NOT NULL)
            ),
            CONSTRAINT chk_notifications_read_state CHECK (
                (is_read = FALSE AND read_at IS NULL)
                OR (is_read = TRUE AND read_at IS NOT NULL)
            )
        );

        CREATE INDEX idx_notifications_citizen_unread
        ON public.notifications (recipient_citizen_id, created_at DESC)
        WHERE recipient_citizen_id IS NOT NULL;

        CREATE INDEX idx_notifications_staff_unread
        ON public.notifications (recipient_staff_id, created_at DESC)
        WHERE recipient_staff_id IS NOT NULL;

        CREATE TABLE public.notification_deliveries (
            delivery_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            notification_id UUID NOT NULL REFERENCES public.notifications(notification_id) ON DELETE RESTRICT,
            channel VARCHAR(20) NOT NULL CHECK (channel IN ('IN_APP', 'EMAIL', 'SMS')),
            status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'SENT', 'FAILED', 'CANCELLED')),
            attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
            next_retry_at TIMESTAMPTZ,
            last_error TEXT,
            sent_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE INDEX idx_notification_deliveries_pending
        ON public.notification_deliveries (next_retry_at)
        WHERE status IN ('PENDING', 'FAILED');

        CREATE TRIGGER trg_notification_deliveries_updated_at
        BEFORE UPDATE ON public.notification_deliveries
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

        CREATE TABLE public.notification_preferences (
            preference_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            citizen_id UUID UNIQUE REFERENCES public.citizen_accounts(citizen_id) ON DELETE RESTRICT,
            staff_id UUID UNIQUE REFERENCES public.staff_accounts(staff_id) ON DELETE RESTRICT,
            email_enabled BOOLEAN NOT NULL DEFAULT TRUE,
            sms_enabled BOOLEAN NOT NULL DEFAULT FALSE,
            in_app_enabled BOOLEAN NOT NULL DEFAULT TRUE,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_notification_preferences_owner CHECK (
                (citizen_id IS NOT NULL AND staff_id IS NULL)
                OR (citizen_id IS NULL AND staff_id IS NOT NULL)
            )
        );

        CREATE TRIGGER trg_notification_preferences_updated_at
        BEFORE UPDATE ON public.notification_preferences
        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS public.notification_preferences CASCADE;
        DROP TABLE IF EXISTS public.notification_deliveries CASCADE;
        DROP TABLE IF EXISTS public.notifications CASCADE;
        """
    )
