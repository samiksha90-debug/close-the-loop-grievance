BEGIN;

-- 1. Main grievance record
CREATE TABLE grievances (
    grievance_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    tracking_number BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,

    citizen_id UUID NOT NULL
        REFERENCES citizen_accounts(citizen_id) ON DELETE RESTRICT,

    department_id UUID NOT NULL
        REFERENCES departments(department_id) ON DELETE RESTRICT,

    category_id UUID NOT NULL
        REFERENCES grievance_categories(category_id) ON DELETE RESTRICT,

    subject VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,

    district_id UUID NOT NULL
        REFERENCES districts(district_id) ON DELETE RESTRICT,

    location_details TEXT,

    status VARCHAR(30) NOT NULL DEFAULT 'SUBMITTED'
        CHECK (status IN (
            'SUBMITTED',
            'UNDER_REVIEW',
            'IN_PROGRESS',
            'RESOLUTION_SUBMITTED',
            'DISPUTED',
            'CLOSED',
            'REJECTED'
        )),

    priority VARCHAR(20) NOT NULL DEFAULT 'NORMAL'
        CHECK (priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')),

    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    closed_at TIMESTAMPTZ,

    CHECK (subject = TRIM(subject)),
    CHECK (LENGTH(TRIM(subject)) > 0),
    CHECK (LENGTH(TRIM(description)) > 0)
);

CREATE INDEX idx_grievances_citizen
    ON grievances(citizen_id);

CREATE INDEX idx_grievances_department_status
    ON grievances(department_id, status);

CREATE INDEX idx_grievances_category
    ON grievances(category_id);

CREATE INDEX idx_grievances_district
    ON grievances(district_id);

CREATE INDEX idx_grievances_submitted_at
    ON grievances(submitted_at DESC);


-- 2. Assignment history
-- Keeps previous assignments instead of overwriting them.
CREATE TABLE grievance_assignments (
    assignment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    grievance_id UUID NOT NULL
        REFERENCES grievances(grievance_id) ON DELETE RESTRICT,

    officer_id UUID NOT NULL
        REFERENCES officer_profiles(officer_id) ON DELETE RESTRICT,

    assigned_by UUID NOT NULL
        REFERENCES staff_accounts(staff_id) ON DELETE RESTRICT,

    assignment_reason TEXT,

    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    unassigned_at TIMESTAMPTZ,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CHECK (
        (is_active = TRUE AND unassigned_at IS NULL)
        OR
        (is_active = FALSE AND unassigned_at IS NOT NULL)
    )
);

-- A grievance can have only one active officer assignment.
CREATE UNIQUE INDEX uq_one_active_assignment_per_grievance
    ON grievance_assignments(grievance_id)
    WHERE is_active = TRUE;

CREATE INDEX idx_grievance_assignments_officer
    ON grievance_assignments(officer_id);

CREATE INDEX idx_grievance_assignments_grievance
    ON grievance_assignments(grievance_id);


-- 3. Officer-submitted resolutions
CREATE TABLE grievance_resolutions (
    resolution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    grievance_id UUID NOT NULL
        REFERENCES grievances(grievance_id) ON DELETE RESTRICT,

    submitted_by UUID NOT NULL
        REFERENCES officer_profiles(officer_id) ON DELETE RESTRICT,

    resolution_details TEXT NOT NULL,

    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    citizen_response VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (citizen_response IN (
            'PENDING',
            'ACCEPTED',
            'DISPUTED'
        )),

    citizen_response_details TEXT,
    citizen_responded_at TIMESTAMPTZ,

    CHECK (LENGTH(TRIM(resolution_details)) > 0),

    CHECK (
        (citizen_response = 'PENDING'
            AND citizen_responded_at IS NULL)
        OR
        (citizen_response IN ('ACCEPTED', 'DISPUTED')
            AND citizen_responded_at IS NOT NULL)
    )
);

CREATE INDEX idx_resolutions_grievance
    ON grievance_resolutions(grievance_id);

CREATE INDEX idx_resolutions_response
    ON grievance_resolutions(citizen_response);


COMMIT;