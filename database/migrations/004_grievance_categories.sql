
-- ============================================================
-- INCURSION DATABASE
-- MIGRATION 004: GRIEVANCE CATEGORIES
-- PostgreSQL 19
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- 1. GRIEVANCE CATEGORIES
-- Each category belongs to one department.
-- ------------------------------------------------------------

CREATE TABLE grievance_categories (
    category_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    department_id UUID NOT NULL
        REFERENCES departments(department_id)
        ON DELETE RESTRICT,

    category_name VARCHAR(150) NOT NULL,

    description TEXT,

    default_sla_hours INTEGER
        CHECK (
            default_sla_hours IS NULL
            OR default_sla_hours > 0
        ),

    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_category_name_per_department
    ON grievance_categories (
        department_id,
        LOWER(category_name)
    );

CREATE INDEX idx_categories_department
    ON grievance_categories(department_id);


-- ------------------------------------------------------------
-- 2. OFFICER CATEGORY ASSIGNMENTS
-- Many-to-many relationship.
-- ------------------------------------------------------------

CREATE TABLE officer_categories (
    officer_id UUID NOT NULL
        REFERENCES officer_profiles(officer_id)
        ON DELETE RESTRICT,

    category_id UUID NOT NULL
        REFERENCES grievance_categories(category_id)
        ON DELETE RESTRICT,

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    assigned_by UUID
        REFERENCES staff_accounts(staff_id)
        ON DELETE RESTRICT,

    PRIMARY KEY (officer_id, category_id)
);

CREATE INDEX idx_officer_categories_category
    ON officer_categories(category_id);

COMMIT;
