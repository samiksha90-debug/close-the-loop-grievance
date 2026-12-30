BEGIN;

-- 1. Evidence attachments
CREATE TABLE grievance_evidence (
    evidence_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    grievance_id UUID NOT NULL
        REFERENCES grievances(grievance_id) ON DELETE RESTRICT,

    uploaded_by_citizen UUID
        REFERENCES citizen_accounts(citizen_id) ON DELETE RESTRICT,

    uploaded_by_staff UUID
        REFERENCES staff_accounts(staff_id) ON DELETE RESTRICT,

    original_filename VARCHAR(255) NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    mime_type VARCHAR(150) NOT NULL,
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0),

    evidence_type VARCHAR(30) NOT NULL DEFAULT 'GENERAL'
        CHECK (evidence_type IN (
            'GENERAL',
            'PHOTO',
            'DOCUMENT',
            'VIDEO',
            'AUDIO',
            'OTHER'
        )),

    scan_status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (scan_status IN (
            'PENDING',
            'CLEAN',
            'REJECTED'
        )),

    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (uploaded_by_citizen IS NOT NULL AND uploaded_by_staff IS NULL)
        OR
        (uploaded_by_citizen IS NULL AND uploaded_by_staff IS NOT NULL)
    )
);

CREATE INDEX idx_evidence_grievance
    ON grievance_evidence(grievance_id);

CREATE INDEX idx_evidence_uploaded_at
    ON grievance_evidence(uploaded_at DESC);


-- 2. Grievance status history
CREATE TABLE grievance_status_history (
    history_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    grievance_id UUID NOT NULL
        REFERENCES grievances(grievance_id) ON DELETE RESTRICT,

    previous_status VARCHAR(30),
    new_status VARCHAR(30) NOT NULL
        CHECK (new_status IN (
            'SUBMITTED',
            'UNDER_REVIEW',
            'IN_PROGRESS',
            'RESOLUTION_SUBMITTED',
            'DISPUTED',
            'CLOSED',
            'REJECTED'
        )),

    changed_by_citizen UUID
        REFERENCES citizen_accounts(citizen_id) ON DELETE RESTRICT,

    changed_by_staff UUID
        REFERENCES staff_accounts(staff_id) ON DELETE RESTRICT,

    change_reason TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (changed_by_citizen IS NOT NULL AND changed_by_staff IS NULL)
        OR
        (changed_by_citizen IS NULL AND changed_by_staff IS NOT NULL)
    ),

    CHECK (
        previous_status IS NULL
        OR previous_status IN (
            'SUBMITTED',
            'UNDER_REVIEW',
            'IN_PROGRESS',
            'RESOLUTION_SUBMITTED',
            'DISPUTED',
            'CLOSED',
            'REJECTED'
        )
    )
);

CREATE INDEX idx_status_history_grievance
    ON grievance_status_history(grievance_id, changed_at DESC);


-- 3. General audit logs
CREATE TABLE audit_logs (
    audit_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    actor_citizen_id UUID
        REFERENCES citizen_accounts(citizen_id) ON DELETE RESTRICT,

    actor_staff_id UUID
        REFERENCES staff_accounts(staff_id) ON DELETE RESTRICT,

    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(100) NOT NULL,
    entity_id UUID,

    old_values JSONB,
    new_values JSONB,

    ip_address INET,
    user_agent TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CHECK (
        (actor_citizen_id IS NOT NULL AND actor_staff_id IS NULL)
        OR
        (actor_citizen_id IS NULL AND actor_staff_id IS NOT NULL)
    )
);

CREATE INDEX idx_audit_actor_citizen
    ON audit_logs(actor_citizen_id);

CREATE INDEX idx_audit_actor_staff
    ON audit_logs(actor_staff_id);

CREATE INDEX idx_audit_entity
    ON audit_logs(entity_type, entity_id);

CREATE INDEX idx_audit_created_at
    ON audit_logs(created_at DESC);

COMMIT;