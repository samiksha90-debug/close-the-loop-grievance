-- Close the Loop — Relational Database Schema (SQLite / PostgreSQL compatible)

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    description TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    mobile VARCHAR(24) DEFAULT '',
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('citizen', 'officer', 'admin')),
    employee_id VARCHAR(40) DEFAULT NULL,
    ward VARCHAR(64) DEFAULT '',
    department_id INTEGER DEFAULT NULL,
    is_verified BOOLEAN NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments (id)
);

CREATE TABLE IF NOT EXISTS otp_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email VARCHAR(160) NOT NULL,
    code VARCHAR(6) NOT NULL,
    purpose VARCHAR(20) NOT NULL CHECK (purpose IN ('login', 'register', 'reset')),
    is_used BOOLEAN NOT NULL DEFAULT 0,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS grievances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id VARCHAR(32) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(40) NOT NULL,
    location_text VARCHAR(255) DEFAULT '',
    ward VARCHAR(64) DEFAULT '',
    latitude REAL DEFAULT NULL,
    longitude REAL DEFAULT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'under_review', 'in_progress', 'resolved', 'reopened', 'closed', 'overdue')),
    priority VARCHAR(16) NOT NULL DEFAULT 'medium'
        CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    citizen_id INTEGER NOT NULL,
    department_id INTEGER DEFAULT NULL,
    assigned_officer_id INTEGER DEFAULT NULL,
    sla_due_at TIMESTAMP DEFAULT NULL,
    citizen_confirmed BOOLEAN DEFAULT NULL,
    citizen_feedback TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP DEFAULT NULL,
    FOREIGN KEY (citizen_id) REFERENCES users (id),
    FOREIGN KEY (department_id) REFERENCES departments (id),
    FOREIGN KEY (assigned_officer_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS grievance_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    grievance_id INTEGER NOT NULL,
    from_status VARCHAR(32) DEFAULT NULL,
    to_status VARCHAR(32) NOT NULL,
    note TEXT DEFAULT '',
    changed_by_user_id INTEGER DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (grievance_id) REFERENCES grievances (id),
    FOREIGN KEY (changed_by_user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS grievance_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    grievance_id INTEGER NOT NULL,
    uploaded_by_user_id INTEGER NOT NULL,
    evidence_type VARCHAR(32) NOT NULL
        CHECK (evidence_type IN ('before', 'after', 'citizen_yes', 'citizen_no', 'supporting')),
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    ai_verified BOOLEAN DEFAULT NULL,
    ai_confidence REAL DEFAULT NULL,
    ai_notes TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (grievance_id) REFERENCES grievances (id),
    FOREIGN KEY (uploaded_by_user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    block_index INTEGER NOT NULL UNIQUE,
    grievance_id INTEGER DEFAULT NULL,
    actor_user_id INTEGER DEFAULT NULL,
    action VARCHAR(80) NOT NULL,
    payload_json TEXT NOT NULL,
    prev_hash VARCHAR(64) NOT NULL,
    curr_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (grievance_id) REFERENCES grievances (id),
    FOREIGN KEY (actor_user_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS sla_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category VARCHAR(40) NOT NULL UNIQUE,
    resolution_hours INTEGER NOT NULL DEFAULT 48,
    escalation_hours INTEGER NOT NULL DEFAULT 60,
    auto_escalate BOOLEAN NOT NULL DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    grievance_id INTEGER DEFAULT NULL,
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id),
    FOREIGN KEY (grievance_id) REFERENCES grievances (id)
);

CREATE INDEX IF NOT EXISTS idx_grievances_tracking_id ON grievances (tracking_id);
CREATE INDEX IF NOT EXISTS idx_grievances_status ON grievances (status);
CREATE INDEX IF NOT EXISTS idx_grievances_citizen_id ON grievances (citizen_id);
CREATE INDEX IF NOT EXISTS idx_grievances_officer_id ON grievances (assigned_officer_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications (user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_grievance_id ON audit_logs (grievance_id);
