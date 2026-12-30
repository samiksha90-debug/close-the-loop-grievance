# INCURSION — DATABASE ARCHITECTURE BLUEPRINT

**Status:** Planning & Design Blueprint (No DDL/code changes executed)  
**Repository:** `close-the-loop-grievance` (Branch: `database`, HEAD: `c7e9eeb`)  
**Target Engine:** PostgreSQL 19 (`incursion_dev`)  
**Evidence Labels:** `CONFIRMED` | `INFERRED` | `RECOMMENDED` | `UNVERIFIED` | `REQUIRES USER DECISION`

---

## 1. Executive Summary

- `CONFIRMED`: `database/docs/live_schema_baseline.sql` (PostgreSQL 19 `pg_dump --schema-only`) proves that **all 17 tables, 24 triggers, 17 PL/pgSQL functions, 1 identity sequence, and all indexes/constraints defined across `001`–`010` are present in `incursion_dev`**, including `officer_profiles` and `staff_reporting_lines` from `003_officer_hierarchy.sql`.
- `CONFIRMED`: `incursion_dev` has **no migration tracking table** (`alembic_version` or `schema_migrations`), **no SLA or notification tables**, and **no backend code implemented yet** (all 27 files in `backend/`, `config/`, `database/*.py`, `database/schema.sql`, and `tests/` are 0 bytes).
- `CONFIRMED`: Several critical workflow, security, and concurrency defects exist in the live schema:
  1. Inserting a row into `grievance_resolutions` does **not** transition `grievances.status` to `RESOLUTION_SUBMITTED`, breaking the subsequent citizen acceptance/dispute trigger (`apply_citizen_resolution_response()`).
  2. Direct `UPDATE grievances SET status = 'CLOSED'` can bypass citizen resolution acceptance.
  3. `record_grievance_status_change()` trusts `app.actor_citizen_id` / `app.actor_staff_id` without verifying actor existence, active status, or transition authority.
  4. Concurrent `staff_reporting_lines` inserts under `READ COMMITTED` can bypass `validate_reporting_line()` and create circular reporting chains.
  5. Suspending an officer or changing `department_id` on parent tables leaves stale active assignments/reporting lines.
  6. `grievance_evidence` lacks uploader authorization, and `audit_logs` / `grievance_status_history` are mutable (`UPDATE`/`DELETE` not blocked) and block system-actor events.
- `RECOMMENDED`: Adopt **Strategy B (Verified Alembic Baseline)** paired with **SQLAlchemy 2.x** and **Pydantic v2**, followed by targeted corrective migrations to fix workflow, security, concurrency, SLA, notification, and audit gaps.

---

## 2. Existing Schema Assessment & Reconciliation

### 2.1 Corrections to Previous Audit (`DATABASE_RECONCILIATION_AUDIT.md`)

- `CONFIRMED`: The previous audit marked `001`–`010` as `UNKNOWN` or `PARTIALLY APPLIED` because `psql -w` could not authenticate (`fe_sendauth: no password supplied`).
- `CONFIRMED`: `live_schema_baseline.sql` resolves those structural unknowns: **every object in `001`–`010` matches the live schema in `incursion_dev`** (note `003_officer_hierarchy.sql` was populated to 114 lines matching the live `officer_profiles` and `staff_reporting_lines` definitions).
- `UNVERIFIED`: Because `live_schema_baseline.sql` is a schema-only dump without ownership/privileges (`Owner: -`), **row counts, role `GRANT`s, table ownership, and non-public schemas** remain unverified.

### 2.2 Object-Level Reconciliation Matrix

| Migration | Live Objects Verified in `live_schema_baseline.sql` | Definition Match | Gaps vs. Business Requirements |
|---|---|---|---|
| `001_initial_schema.sql` | `citizen_accounts`, `staff_accounts`, `admin_profiles`, `uq_citizen_email_lower`, `uq_staff_email_lower`, `chk_admin_department`, `uq_single_active_superior_admin` | **Exact Match** (`CONFIRMED`) | `admin_profiles.is_active = TRUE` not tied to `staff_accounts.account_status = 'ACTIVE'`; no guard against deactivating sole Superior Admin |
| `002_administration.sql` | `districts`, `departments`, `institutions`, `designations`, `fk_admin_department`, 6 unique indexes, 4 FK indexes | **Exact Match** (`CONFIRMED`) | Updating `institutions.department_id` or `designations.department_id` does not re-validate `officer_profiles` |
| `003_officer_hierarchy.sql` | `officer_profiles`, `staff_reporting_lines`, `chk_no_self_reporting`, `chk_reporting_dates`, `uq_active_reporting_subordinate`, 4 indexes | **Exact Match** (`CONFIRMED`) | `is_active` not constrained against `effective_until`; lacks `updated_at` and audit columns on `staff_reporting_lines` |
| `004_grievance_categories.sql` | `grievance_categories`, `officer_categories`, `uq_category_name_per_department`, 2 indexes | **Exact Match** (`CONFIRMED`) | `officer_categories.assigned_by` not restricted to active `ADMIN` / authorized staff |
| `005_grievance_workflow.sql` | `grievances`, `grievances_tracking_number_seq`, `grievance_assignments`, `grievance_resolutions`, `uq_one_active_assignment_per_grievance`, 7 indexes | **Exact Match** (`CONFIRMED`) | `grievances.district_id` not validated against `departments.district_id`; assignments allowed on `CLOSED`/`REJECTED` grievances; `assigned_by` unchecked |
| `006_evidence_audit.sql` | `grievance_evidence`, `grievance_status_history`, `audit_logs`, 7 indexes | **Exact Match** (`CONFIRMED`) | No uploader authorization on `grievance_evidence`; no `sha256_checksum`; `audit_logs` mutable; XOR check blocks system events |
| `007_integrity_constraints.sql` | 7 functions + 7 triggers (`validate_officer_profile`, `validate_admin_profile`, `validate_staff_role_change`, `validate_grievance_department_category`, `validate_grievance_assignment_department`, `validate_officer_category_department`, `validate_reporting_line`) | **Exact Match** (`CONFIRMED`) | Race conditions under `READ COMMITTED` (`validate_reporting_line`, role/profile triggers); parent `department_id` updates unguarded |
| `008_workflow_lifecycle.sql` | `set_updated_at` (8 triggers) + `validate_grievance_status_transition` (`trg_validate_grievance_status_transition`) | **Exact Match** (`CONFIRMED`) | Missing `set_updated_at` on `grievances`; `IN_PROGRESS` doesn't require active assignment; direct `CLOSED` bypasses citizen acceptance |
| `009_history_resolution_validation.sql` | 5 functions + 5 triggers + `uq_one_pending_resolution_per_grievance` | **Exact Match** (`CONFIRMED`) | Inserting resolution does not set `grievances.status = 'RESOLUTION_SUBMITTED'`; actor GUCs not verified against active DB identity/role |
| `010_officer_eligibility.sql` | 3 functions + 3 triggers (`validate_officer_assignment_eligibility`, `validate_reporting_officer_eligibility`, `validate_resolution_officer_eligibility`) | **Exact Match** (`CONFIRMED`) | `v_verification_status VARCHAR(20)` vs `VARCHAR(30)` in `003`; suspending/rejecting officer leaves active assignments/reporting lines |

---

## 3. Target Database Architecture

### 3.1 Entity Relationship Architecture

- **Identity & Access:** `citizen_accounts` (1) — submits —> (*) `grievances`. `staff_accounts` (1) — specializes to — (0..1) `admin_profiles` OR (0..1) `officer_profiles` (mutually exclusive by `role`).
- **Geography & Administration:** `districts` (1) —> (*) `departments` (1) —> (*) `institutions`, `designations`, `grievance_categories`.
- **Officer Hierarchy:** `officer_profiles` (*) <— `staff_reporting_lines` —> (*) `officer_profiles` (subordinate to supervisor, max 1 active supervisor per subordinate). `officer_profiles` (*) <— `officer_categories` —> (*) `grievance_categories`.
- **Grievance Lifecycle:** `grievances` (1) —> (*) `grievance_assignments`, (*) `grievance_resolutions`, (*) `grievance_evidence`, (*) `grievance_status_history`.
- **SLA & Notifications (New):** `sla_policies` (1) —> (*) `grievance_sla_tracking` (1:1 per grievance) —> (*) `sla_escalations`. `notifications` (1) —> (*) `notification_deliveries`.
- **Audit (Hardened):** `audit_logs` (append-only, supports `CITIZEN`, `STAFF`, `SYSTEM` actors, optional hash chain).

### 3.2 Existing Tables — Required Corrective Alterations (`RECOMMENDED`)

All 17 existing tables are retained with their primary keys and core columns preserved:

1. **`admin_profiles`**: Add trigger/check ensuring `staff_accounts.account_status = 'ACTIVE'` when `is_active = TRUE`; add `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`. Prevent deactivating the sole active `SUPERIOR_ADMIN` unless replaced in the same transaction (deferrable constraint trigger or explicit backend/DB guard).
2. **`staff_reporting_lines`**: Add `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `assigned_by UUID REFERENCES staff_accounts(staff_id) ON DELETE RESTRICT`, and `CHECK ((is_active = TRUE AND effective_until IS NULL) OR (is_active = FALSE))` (or allow scheduled `effective_until >= effective_from` while preventing expired active rows).
3. **`grievances`**: Add `trg_grievances_updated_at` (`BEFORE UPDATE`). Add trigger validating `departments.district_id = NEW.district_id`. Add `reopened_count INTEGER NOT NULL DEFAULT 0 CHECK (reopened_count >= 0)` if reopening metrics are needed.
4. **`grievance_assignments`**: Prevent inserts/activations when `grievances.status IN ('CLOSED', 'REJECTED')`. Validate `assigned_by` is an `ACTIVE` `ADMIN` (Superior Admin, or Department Admin of `grievances.department_id`) or an `ACTIVE`/`VERIFIED` supervisor in that department.
5. **`grievance_evidence`**: Add `sha256_checksum CHAR(64)`, `retention_until TIMESTAMPTZ`, `deleted_at TIMESTAMPTZ` (soft-delete metadata only after retention/admin approval). Add trigger verifying uploader authorization (citizen owner or active department officer/admin).
6. **`grievance_status_history`**: Make append-only (`BEFORE UPDATE OR DELETE` raises exception). Add `changed_by_system BOOLEAN NOT NULL DEFAULT FALSE` and update actor XOR constraint to allow `(citizen XOR staff XOR system)`.
7. **`audit_logs`**: Make append-only (`BEFORE UPDATE OR DELETE` raises exception). Add `actor_type VARCHAR(20) NOT NULL DEFAULT 'STAFF'` (`'CITIZEN'`, `'STAFF'`, `'SYSTEM'`), `prev_hash CHAR(64)`, `record_hash CHAR(64)` (computed via `BEFORE INSERT` trigger for tamper-evidence aligned with Frontend ledger UI).

### 3.3 New Tables Required (`RECOMMENDED`)

#### A. SLA Management (3 Tables — avoids overloading `grievance_categories` with mutable policy history & pause/breach state)
1. **`sla_policies`**
   - **Purpose:** Department/category/priority-specific SLA rules (supports `system_sla_settings.html` thresholds).
   - **Columns:** `policy_id UUID PK DEFAULT gen_random_uuid()`, `department_id UUID NULL FK -> departments ON DELETE RESTRICT`, `category_id UUID NULL FK -> grievance_categories ON DELETE RESTRICT`, `priority VARCHAR(20) NULL CHECK (priority IN ('LOW','NORMAL','HIGH','URGENT'))`, `response_hours INTEGER NOT NULL CHECK (response_hours > 0)`, `resolution_hours INTEGER NOT NULL CHECK (resolution_hours > 0)`, `escalation_warning_hours INTEGER NOT NULL CHECK (escalation_warning_hours > 0)`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - **Indexes:** Partial unique index on `(COALESCE(department_id, '00000000-0000-0000-0000-000000000000'), COALESCE(category_id, '00000000-0000-0000-0000-000000000000'), COALESCE(priority, '')) WHERE is_active = TRUE`.
2. **`grievance_sla_tracking`**
   - **Purpose:** Track active SLA clock, pause/resume (e.g., paused while `RESOLUTION_SUBMITTED` awaits citizen response), and breach state per grievance.
   - **Columns:** `sla_tracking_id UUID PK DEFAULT gen_random_uuid()`, `grievance_id UUID NOT NULL UNIQUE FK -> grievances ON DELETE RESTRICT`, `policy_id UUID NOT NULL FK -> sla_policies ON DELETE RESTRICT`, `started_at TIMESTAMPTZ NOT NULL`, `due_at TIMESTAMPTZ NOT NULL`, `paused_at TIMESTAMPTZ NULL`, `total_paused_seconds BIGINT NOT NULL DEFAULT 0 CHECK (total_paused_seconds >= 0)`, `breached_at TIMESTAMPTZ NULL`, `is_breached BOOLEAN NOT NULL DEFAULT FALSE`, `completed_at TIMESTAMPTZ NULL`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - **Indexes:** `idx_sla_due_active` on `(due_at) WHERE completed_at IS NULL AND paused_at IS NULL AND is_breached = FALSE`.
3. **`sla_escalations`**
   - **Purpose:** Immutable log of SLA escalation levels and target supervisors/admins.
   - **Columns:** `escalation_id UUID PK DEFAULT gen_random_uuid()`, `grievance_id UUID NOT NULL FK -> grievances ON DELETE RESTRICT`, `sla_tracking_id UUID NOT NULL FK -> grievance_sla_tracking ON DELETE RESTRICT`, `escalation_level INTEGER NOT NULL CHECK (escalation_level > 0)`, `escalated_to_staff_id UUID NOT NULL FK -> staff_accounts ON DELETE RESTRICT`, `reason TEXT NOT NULL`, `escalated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - **Unique:** `uq_grievance_escalation_level` on `(grievance_id, escalation_level)`.

#### B. Notifications (3 Tables)
1. **`notifications`**
   - **Purpose:** In-app notification inbox + read state for citizens and staff.
   - **Columns:** `notification_id UUID PK DEFAULT gen_random_uuid()`, `recipient_citizen_id UUID NULL FK -> citizen_accounts ON DELETE RESTRICT`, `recipient_staff_id UUID NULL FK -> staff_accounts ON DELETE RESTRICT`, `grievance_id UUID NULL FK -> grievances ON DELETE RESTRICT`, `event_type VARCHAR(50) NOT NULL`, `title VARCHAR(200) NOT NULL`, `message TEXT NOT NULL`, `is_read BOOLEAN NOT NULL DEFAULT FALSE`, `read_at TIMESTAMPTZ NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - **Check:** Citizen XOR Staff recipient; `(is_read = FALSE AND read_at IS NULL) OR (is_read = TRUE AND read_at IS NOT NULL)`.
   - **Indexes:** Partial indexes for unread inbox queries per citizen and per staff.
2. **`notification_deliveries`**
   - **Purpose:** Outbound channel delivery & retry tracking (email/SMS/push) decoupled from UI read state.
   - **Columns:** `delivery_id UUID PK DEFAULT gen_random_uuid()`, `notification_id UUID NOT NULL FK -> notifications ON DELETE RESTRICT`, `channel VARCHAR(20) NOT NULL CHECK (channel IN ('IN_APP','EMAIL','SMS'))`, `status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','SENT','FAILED','CANCELLED'))`, `attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0)`, `next_retry_at TIMESTAMPTZ NULL`, `last_error TEXT NULL`, `sent_at TIMESTAMPTZ NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
3. **`notification_preferences`**
   - **Purpose:** Per-user channel opt-in/opt-out settings.
   - **Columns:** `preference_id UUID PK DEFAULT gen_random_uuid()`, `citizen_id UUID NULL UNIQUE FK -> citizen_accounts`, `staff_id UUID NULL UNIQUE FK -> staff_accounts`, `email_enabled BOOLEAN NOT NULL DEFAULT TRUE`, `sms_enabled BOOLEAN NOT NULL DEFAULT FALSE`, `in_app_enabled BOOLEAN NOT NULL DEFAULT TRUE`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()` (with Citizen XOR Staff check).

---

## 4. Database Security Architecture

### 4.1 Critical Principle: GUCs Are Attribution, Not Authentication
- `CONFIRMED`: `009_history_resolution_validation.sql` reads `current_setting('app.actor_citizen_id', TRUE)` and `current_setting('app.actor_staff_id', TRUE)`.
- `RECOMMENDED`: **Never treat PostgreSQL session variables (`app.actor_*`) as trustworthy authentication credentials.** Any DB session with `SET` privileges could spoof them.
- **Layer Separation:**
  - **Authentication (API Middleware / Auth Service):** Verifies JWT/session token, checks password hash (`argon2id` / `bcrypt`), confirms `account_status = 'ACTIVE'`.
  - **Authorization (Backend Service Layer):** Enforces RBAC and resource scoping (citizen owns grievance, Department Admin scoped to `department_id`, Superior Admin global, Officer assigned/department-scoped) **before** executing DB writes.
  - **Database Permissions (PostgreSQL Roles):** Application connects as a least-privilege role (`incursion_app`) with **no `SUPERUSER`**, **no `BYPASSRLS`**, and **no `UPDATE`/`DELETE` privileges on `audit_logs` or `grievance_status_history`**. Migration role (`incursion_migrator`) owns schema objects and is never used by the web runtime.
  - **Actor Context Propagation:** Within an authenticated `BEGIN ... COMMIT` transaction, the backend executes `SET LOCAL app.actor_citizen_id = :id` (or `app.actor_staff_id`, or `app.actor_system = 'true'`). `SET LOCAL` automatically resets at transaction end, preventing connection-pool bleed.
  - **Data Integrity (PostgreSQL Constraints & Triggers):** Enforce invariants that must hold regardless of caller: role/profile exclusivity, department/institution/designation/district consistency, cycle-free reporting, single active assignment, single pending resolution, state-machine validity, and append-only audit logs.

---

## 5. Grievance State Machine Design

### 5.1 Resolving Existing Defects
- **Defect 1 (Resolution-to-Status Desync):** Add `AFTER INSERT ON grievance_resolutions` trigger (`apply_resolution_submission()`) that sets `SET LOCAL app.internal_transition = 'true'` and updates `grievances.status = 'RESOLUTION_SUBMITTED'`.
- **Defect 2 (Direct `CLOSED` / `DISPUTED` Bypass):** In `validate_grievance_status_transition()`, reject transitions to `CLOSED` or `DISPUTED` unless `current_setting('app.internal_resolution_sync', TRUE) = 'true'` (set only by `apply_citizen_resolution_response()`).
- **Defect 3 (`IN_PROGRESS` Without Assignment):** Require an active row in `grievance_assignments` before transitioning to `IN_PROGRESS`.

### 5.2 State-Transition Matrix

| Previous Status | New Status | Permitted Actor | Required Conditions | DB Enforcement | Backend Authorization | Audit Event |
|---|---|---|---|---|---|---|
| *(New)* | `SUBMITTED` | `CITIZEN` (owner) | Valid `department_id`, `category_id` in dept, `district_id = dept.district_id` | `grievances` checks + `trg_validate_grievance_department_category` + district check | Authenticated active citizen | `GRIEVANCE_SUBMITTED` |
| `SUBMITTED` | `UNDER_REVIEW` | `ADMIN` (Superior / Dept) or `OFFICER` (dept) | Active staff in scope | `trg_validate_grievance_status_transition` | Dept match or Superior Admin | `GRIEVANCE_UNDER_REVIEW` |
| `UNDER_REVIEW` | `IN_PROGRESS` | `ADMIN` (Superior / Dept) | Active `grievance_assignments` row exists for verified active officer | Assignment eligibility trigger + active assignment check on transition | Dept match or Superior Admin | `GRIEVANCE_ASSIGNED_IN_PROGRESS` |
| `IN_PROGRESS` | `RESOLUTION_SUBMITTED` | `OFFICER` (assigned) | Active verified officer == active assigned officer; no other `PENDING` resolution | `trg_validate_resolution_submission` + `apply_resolution_submission()` | Assigned officer only | `RESOLUTION_SUBMITTED` |
| `RESOLUTION_SUBMITTED` | `CLOSED` | `CITIZEN` (owner) | `grievance_resolutions.citizen_response` updated `PENDING -> ACCEPTED` | `trg_validate_citizen_resolution_response` + `apply_citizen_resolution_response()` | Authenticated owner citizen | `RESOLUTION_ACCEPTED_CLOSED` |
| `RESOLUTION_SUBMITTED` | `DISPUTED` | `CITIZEN` (owner) | `grievance_resolutions.citizen_response` updated `PENDING -> DISPUTED` | `trg_validate_citizen_resolution_response` + `apply_citizen_resolution_response()` | Authenticated owner citizen | `RESOLUTION_DISPUTED` |
| `DISPUTED` | `IN_PROGRESS` | `OFFICER` (assigned) / `ADMIN` | Active assignment exists (or reassigned) | State machine trigger | Assigned officer / dept admin | `GRIEVANCE_REINVESTIGATION` |
| `DISPUTED` | `RESOLUTION_SUBMITTED` | `OFFICER` (assigned) | New `grievance_resolutions` row inserted (`PENDING`) | `trg_validate_resolution_submission` + `apply_resolution_submission()` | Assigned officer only | `RESOLUTION_RESUBMITTED` |
| `SUBMITTED` / `UNDER_REVIEW` / `IN_PROGRESS` | `REJECTED` | `ADMIN` (Superior / Dept) | Rejection reason provided | State machine trigger + terminal `closed_at` | Dept admin (scoped) / Superior Admin | `GRIEVANCE_REJECTED` |
| `CLOSED` / `REJECTED` | *(Any)* | *(None — Terminal)* | Blocked | `trg_validate_grievance_status_transition` raises exception | Rejected | *(None)* |

---

## 6. Concurrency, Locking & Reliability

- **Reporting Hierarchy Cycles (`007`):** Lock both `officer_profiles` rows (`WHERE officer_id IN (NEW.subordinate_officer_id, NEW.supervisor_officer_id) ORDER BY officer_id FOR UPDATE`) before running the `WITH RECURSIVE` cycle check.
- **Role/Profile Consistency (`007`):** Lock `staff_accounts` (`FOR SHARE`) in `validate_officer_profile()` and `validate_admin_profile()`.
- **Assignment & Resolution Races:** `validate_resolution_submission()` locks `grievances` (`FOR UPDATE`) and should also lock active `grievance_assignments` (`FOR SHARE`). `uq_one_active_assignment_per_grievance` and `uq_one_pending_resolution_per_grievance` provide index-level race protection.
- **Suspension / Department Transfer Cascade:** Add triggers on `staff_accounts` (`UPDATE OF account_status`) and `officer_profiles` (`UPDATE OF verification_status, department_id`) that either block changes while active assignments/reporting lines exist or atomically deactivate them in the same transaction.

---

## 7. Backend Integration Contract (Python / SQLAlchemy 2.x / FastAPI)

- **Model Organization:** `database/models/` split by domain (`identity.py`, `administration.py`, `hierarchy.py`, `grievance.py`, `sla.py`, `notification.py`, `audit.py`) sharing a single `DeclarativeBase` and `MetaData` with explicit naming conventions for constraints/indexes.
- **Session & Transaction Lifecycle:** `database/database.py` provides `create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)` and a request-scoped `Session` dependency (`with SessionLocal() as session: with session.begin(): ...`).
- **Auth Teammate Contract (`REQUIRES USER DECISION`):**
  - Auth teammate provides `ActorContext(actor_type: Literal["CITIZEN","STAFF","SYSTEM"], actor_id: UUID, role: str, admin_type: Optional[str], department_id: Optional[UUID])`.
  - DB layer provides `set_actor_context(session: Session, actor: ActorContext)` executing `SET LOCAL app.actor_citizen_id` / `app.actor_staff_id` / `app.actor_system` at transaction start.
  - Auth teammate must store only `argon2id` or `bcrypt` hashes in `password_hash`, never plaintext.
- **Error Handling:** Map PostgreSQL `IntegrityError` (`23505` unique, `23503` FK, `23514` check) and `RaiseException` (`P0001` from triggers) to structured domain exceptions (`ConflictError`, `AuthorizationError`, `InvalidStateTransitionError`).

---

## 8. Testing Blueprint (Dedicated `incursion_test` DB)

| Category | Scenario | Setup | Action | Expected Result | Level |
|---|---|---|---|---|---|
| Identity | Citizen & staff email uniqueness | Existing citizen/staff email | Insert mixed-case duplicate email | Rejected (`23505` on `uq_*_email_lower`) | DB |
| Identity | Role/profile exclusivity | Staff with `role='ADMIN'` | Insert `officer_profiles` row | Rejected by `trg_validate_officer_profile` | DB |
| Identity | Single active Superior Admin | 1 active `SUPERIOR_ADMIN` | Insert 2nd active `SUPERIOR_ADMIN` | Rejected by `uq_single_active_superior_admin` | DB |
| Admin Scope | Dept Admin cross-dept action | Dept Admin for Dept A | Assign officer or manage Dept B grievance | Rejected (`403 Forbidden`) | Backend |
| Hierarchy | Reporting cycle prevention | `A -> B -> C` active lines | Insert `C -> A` | Rejected by `trg_validate_reporting_line` | DB |
| Hierarchy | Officer suspension & verification | `PENDING` or `SUSPENDED` officer | Assign grievance or submit resolution | Rejected by `010` eligibility triggers | DB |
| Grievance | District/dept/category consistency | Dept A in District 1 | Create grievance with District 2 or Dept B category | Rejected by trigger | DB |
| Resolution | Auto-transition & owner response | `IN_PROGRESS` grievance + assigned officer | Officer inserts resolution; citizen owner accepts | Status `IN_PROGRESS -> RESOLUTION_SUBMITTED -> CLOSED` | DB + Backend |
| Resolution | Direct `CLOSED` bypass | `RESOLUTION_SUBMITTED` grievance | Staff runs `UPDATE grievances SET status='CLOSED'` | Rejected by state machine trigger | DB |
| Evidence & Audit | Unauthorized upload & audit mutation | Non-owner citizen / `incursion_app` role | Upload evidence or `DELETE FROM audit_logs` | Rejected by trigger / DB permissions | DB |
| Reliability | Concurrent cycle & resolution | 2 parallel sessions (`A->B`, `B->A`) | Commit concurrently | 1 succeeds, 1 fails cleanly; no cycle | DB |
| Migrations | Fresh upgrade & downgrade | Empty `incursion_test` DB | `alembic upgrade head` -> `downgrade base` -> `upgrade head` | Clean schema parity | Migration |

---

## 9. Open Decisions & Assumptions

- `REQUIRES USER DECISION`: Approve **Python 3.14 + FastAPI + SQLAlchemy 2.x + Alembic + Pydantic v2 + Pytest** as the official backend stack.
- `REQUIRES USER DECISION`: Confirm whether `incursion_dev` currently contains any seed/test rows that must be preserved, and capture table privileges (`\dp`) interactively.
- `REQUIRES USER DECISION`: Confirm hash-chaining scope on `audit_logs` (PostgreSQL `BEFORE INSERT` SHA-256 chain vs external anchor) and evidence object storage provider (local filesystem vs S3-compatible).
- `UNVERIFIED`: Live row counts, DB user/role grants, and non-public schemas in `incursion_dev`.
