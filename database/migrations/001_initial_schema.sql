-- =====================================================
-- INCURSION DATABASE
-- MIGRATION 001: IDENTITY FOUNDATION
-- PostgreSQL 19
-- =====================================================

BEGIN;

CREATE TABLE citizen_accounts (
    citizen_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    full_name VARCHAR(150) NOT NULL,

    email VARCHAR(255) NOT NULL,

    password_hash TEXT NOT NULL,

    account_status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE'
        CHECK (
            account_status IN (
                'ACTIVE',
                'SUSPENDED',
                'DEACTIVATED'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_citizen_email_lower
ON citizen_accounts (LOWER(email));

CREATE TABLE staff_accounts (
    staff_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    employee_id VARCHAR(50) NOT NULL UNIQUE,

    full_name VARCHAR(150) NOT NULL,

    official_email VARCHAR(255) NOT NULL,

    mobile_number VARCHAR(15) NOT NULL,

    password_hash TEXT NOT NULL,

    role VARCHAR(20) NOT NULL
        CHECK (
            role IN ('OFFICER', 'ADMIN')
        ),

    account_status VARCHAR(30) NOT NULL
        DEFAULT 'PENDING_VERIFICATION'
        CHECK (
            account_status IN (
                'PENDING_VERIFICATION',
                'ACTIVE',
                'SUSPENDED',
                'DEACTIVATED',
                'REJECTED'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_staff_email_lower
ON staff_accounts (LOWER(official_email));

CREATE TABLE admin_profiles (
    admin_id UUID PRIMARY KEY
        REFERENCES staff_accounts(staff_id)
        ON DELETE RESTRICT,

    admin_type VARCHAR(30) NOT NULL
        CHECK (
            admin_type IN (
                'SUPERIOR_ADMIN',
                'DEPARTMENT_ADMIN'
            )
        ),

    department_id UUID,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_admin_department
        CHECK (
            (
                admin_type = 'SUPERIOR_ADMIN'
                AND department_id IS NULL
            )
            OR
            (
                admin_type = 'DEPARTMENT_ADMIN'
                AND department_id IS NOT NULL
            )
        )
);

CREATE UNIQUE INDEX uq_single_active_superior_admin
ON admin_profiles (admin_type)
WHERE admin_type = 'SUPERIOR_ADMIN'
AND is_active = TRUE;

COMMIT;
