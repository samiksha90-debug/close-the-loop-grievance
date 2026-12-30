
-- ============================================================
-- INCURSION DATABASE
-- MIGRATION 002: GOVERNMENT ADMINISTRATION
-- PostgreSQL 19
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- 1. DISTRICTS
-- ------------------------------------------------------------

CREATE TABLE districts (
    district_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    district_name VARCHAR(150) NOT NULL,

    district_code VARCHAR(30) NOT NULL UNIQUE,

    state_name VARCHAR(100) NOT NULL DEFAULT 'Maharashtra',

    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_district_name_state
    ON districts (LOWER(district_name), LOWER(state_name));


-- ------------------------------------------------------------
-- 2. DEPARTMENTS
-- ------------------------------------------------------------

CREATE TABLE departments (
    department_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    district_id UUID NOT NULL
        REFERENCES districts(district_id)
        ON DELETE RESTRICT,

    department_name VARCHAR(150) NOT NULL,

    department_code VARCHAR(50) NOT NULL,

    description TEXT,

    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_department_code_per_district
        UNIQUE (district_id, department_code)
);

CREATE UNIQUE INDEX uq_department_name_per_district
    ON departments (district_id, LOWER(department_name));


-- ------------------------------------------------------------
-- 3. INSTITUTIONS
-- ------------------------------------------------------------

CREATE TABLE institutions (
    institution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    department_id UUID NOT NULL
        REFERENCES departments(department_id)
        ON DELETE RESTRICT,

    institution_name VARCHAR(200) NOT NULL,

    institution_code VARCHAR(50) NOT NULL,

    institution_type VARCHAR(100),

    address TEXT,

    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_institution_code_per_department
        UNIQUE (department_id, institution_code)
);

CREATE UNIQUE INDEX uq_institution_name_per_department
    ON institutions (department_id, LOWER(institution_name));


-- ------------------------------------------------------------
-- 4. DESIGNATIONS
-- ------------------------------------------------------------

CREATE TABLE designations (
    designation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    department_id UUID NOT NULL
        REFERENCES departments(department_id)
        ON DELETE RESTRICT,

    designation_name VARCHAR(150) NOT NULL,

    description TEXT,

    hierarchy_level INTEGER NOT NULL DEFAULT 1
        CHECK (hierarchy_level > 0),

    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_designation_per_department
    ON designations (
        department_id,
        LOWER(designation_name)
    );


-- ------------------------------------------------------------
-- 5. CONNECT DEPARTMENT ADMINS TO DEPARTMENTS
-- ------------------------------------------------------------

ALTER TABLE admin_profiles
ADD CONSTRAINT fk_admin_department
FOREIGN KEY (department_id)
REFERENCES departments(department_id)
ON DELETE RESTRICT;


-- ------------------------------------------------------------
-- 6. SUPPORTING INDEXES
-- ------------------------------------------------------------

CREATE INDEX idx_departments_district
    ON departments(district_id);

CREATE INDEX idx_institutions_department
    ON institutions(department_id);

CREATE INDEX idx_designations_department
    ON designations(department_id);

CREATE INDEX idx_admin_profiles_department
    ON admin_profiles(department_id);

COMMIT;
