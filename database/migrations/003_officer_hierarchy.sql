
-- ============================================================
-- INCURSION DATABASE
-- MIGRATION 003: OFFICER PROFILES AND REPORTING HIERARCHY
-- PostgreSQL 19
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- 1. OFFICER PROFILES
-- One profile per officer account.
-- Each officer has one active organizational assignment.
-- ------------------------------------------------------------

CREATE TABLE officer_profiles (
    officer_id UUID PRIMARY KEY
        REFERENCES staff_accounts(staff_id)
        ON DELETE RESTRICT,

    department_id UUID NOT NULL
        REFERENCES departments(department_id)
        ON DELETE RESTRICT,

    institution_id UUID NOT NULL
        REFERENCES institutions(institution_id)
        ON DELETE RESTRICT,

    designation_id UUID NOT NULL
        REFERENCES designations(designation_id)
        ON DELETE RESTRICT,

    verification_status VARCHAR(30) NOT NULL
        DEFAULT 'PENDING'
        CHECK (
            verification_status IN (
                'PENDING',
                'VERIFIED',
                'REJECTED'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ------------------------------------------------------------
-- 2. REPORTING HIERARCHY
-- Records which officer reports to which other officer.
-- ------------------------------------------------------------

CREATE TABLE staff_reporting_lines (
    reporting_line_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(),

    subordinate_officer_id UUID NOT NULL
        REFERENCES officer_profiles(officer_id)
        ON DELETE RESTRICT,

    supervisor_officer_id UUID NOT NULL
        REFERENCES officer_profiles(officer_id)
        ON DELETE RESTRICT,

    effective_from DATE NOT NULL DEFAULT CURRENT_DATE,

    effective_until DATE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_no_self_reporting
        CHECK (
            subordinate_officer_id <>
            supervisor_officer_id
        ),

    CONSTRAINT chk_reporting_dates
        CHECK (
            effective_until IS NULL
            OR effective_until >= effective_from
        )
);


-- ------------------------------------------------------------
-- 3. ONE ACTIVE REPORTING LINE PER SUBORDINATE
-- ------------------------------------------------------------

CREATE UNIQUE INDEX uq_active_reporting_subordinate
    ON staff_reporting_lines (subordinate_officer_id)
    WHERE is_active = TRUE;


-- ------------------------------------------------------------
-- 4. SUPPORTING INDEXES
-- ------------------------------------------------------------

CREATE INDEX idx_officer_department
    ON officer_profiles(department_id);

CREATE INDEX idx_officer_institution
    ON officer_profiles(institution_id);

CREATE INDEX idx_officer_designation
    ON officer_profiles(designation_id);

CREATE INDEX idx_reporting_supervisor
    ON staff_reporting_lines(supervisor_officer_id);


COMMIT;
