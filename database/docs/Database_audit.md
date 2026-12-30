# INCURSION — COMPLETE DATABASE RECONCILIATION AUDIT

**Audit Date:** 2026-12-31  
**Repository:** `close-the-loop-grievance` (Branch: `database`, HEAD: `c7e9eeb`)  
**Target Database:** PostgreSQL 19 (`incursion_dev`)  
**Audit Mode:** Read-only reconciliation audit (zero repository or database modifications executed)

---

## 1. Executive Summary

### Confirmed Facts
- The repository is a **Python-scaffolded** project (`backend/`, `config/`, `database/`, `tests/`), with **all 27 Python/SQL scaffold files (`backend/**/*.py`, `config/config.py`, `database/database.py`, `database/models.py`, `database/schema.sql`, `tests/*.py`) currently 0-byte empty placeholders**.
- The `Frontend/` directory contains static Tailwind HTML prototypes with local DOM-only scripts and no backend API calls.
- `database/migrations/` is **untracked in Git** and contains 10 SQL files (`001`–`010`). `003_officer_hierarchy.sql` was previously 0 bytes and was subsequently populated by the user (114 lines), after which execution against `incursion_dev` failed because `officer_profiles` already existed.
- Confirmed live observations from `incursion_dev` show that `officer_profiles` and `staff_reporting_lines`—along with triggers defined in `007_integrity_constraints.sql`, `008_workflow_lifecycle.sql`, and `010_officer_eligibility.sql`—already exist in `incursion_dev`.
- Automated read-only `psql -w` inspection of `incursion_dev` failed with `fe_sendauth: no password supplied` because no `.pgpass` / `pgpass.conf` or `PGPASSWORD` credential is configured for non-interactive authentication.
- No migration tracking table (e.g., `schema_migrations` or `alembic_version`) is defined in `001`–`010`.

### Inferences
- `incursion_dev` was previously migrated (likely via an external SQL client or earlier local session) through at least parts of `001`–`010` before `003_officer_hierarchy.sql` was lost/emptied on disk and later restored.
- Because `001`–`010` are non-idempotent (`CREATE TABLE`, `CREATE INDEX`, `CREATE TRIGGER` without `IF NOT EXISTS` or `OR REPLACE` on triggers), re-running any already-applied migration against `incursion_dev` will fail.

### Recommendations
- **Adopt Strategy B (Establish a Verified Baseline)** using **Alembic + SQLAlchemy** (matching the Python backend scaffold) once a read-only `pg_dump --schema-only` / catalog inspection of `incursion_dev` is completed interactively.
- **Do not rebuild (`Strategy C`)** `incursion_dev` unless a verified backup confirms no needed state exists, and **do not re-run `001`–`010` directly** against `incursion_dev`.
- Address **critical security and workflow gaps** (authorization bypass in status transitions, missing resolution-to-status automation, cross-department drift on `UPDATE`, concurrency race conditions, and missing SLA/notification tables) via versioned corrective migrations after baselining.

---

## 2. Repository Audit (Phase A)

| Area | Confirmed Observation |
|---|---|
| **Git Branch & HEAD** | Branch `database` at commit `c7e9eeb` (`Merge pull request #1 from samiksha90-debug/backend-scaffold`). |
| **Working Tree** | `database/migrations/` is **untracked** in Git. No modified tracked files prior to this report. |
| **Migration Files** | `001_initial_schema.sql` through `010_officer_eligibility.sql` all exist in `database/migrations/`. `003_officer_hierarchy.sql` was 0 bytes on initial inspection and was subsequently populated by the user (114 lines). |
| **Config & Secrets Hygiene** | No `.gitignore`, `.env`, `.env.example`, `requirements.txt`, `pyproject.toml`, or `alembic.ini` exists. |
| **Database Docs & Seeds** | `database/docs/` and `database/seeds/` were both empty prior to creating this report. `database/schema.sql`, `database/database.py`, `database/models.py` are **0 bytes**. |
| **Backend Implementation** | 17 files under `backend/` (`audit/`, `evidence/`, `grievance/`, `routes/`, `routing/`, `security/`, `services/`, `sla/`) and `config/config.py` are **0 bytes**. No web framework (FastAPI/Flask) or ORM is installed or pinned. |
| **Tests** | 6 files under `tests/` (`test_audit.py`, `test_auth.py`, `test_grievance.py`, `test_routing.py`, `test_sla.py`, `test_verification.py`) are **0 bytes**. |
| **Runtime Environment** | `Python 3.14.7` (`pip 26.2.1`) is installed at `%LOCALAPPDATA%\Programs\Python\Python314\python.exe`. `psql (PostgreSQL) 19.0` is installed. Neither `dotnet` nor `node` is installed. `.vscode/launch.json` contains an unused `"Dart & Flutter"` template. |
| **Frontend (`Frontend/`)** | Static HTML/Tailwind prototypes (`admin/`, `citizen/`, `officer/`, `login_registration*.html`) with local DOM scripts only—no `fetch`/`axios`/API contracts wired yet. |

---

## 3. Migration-by-Migration Audit (Phase B)

All 10 files in `database/migrations/` were read in full. None of the migrations are idempotent (`CREATE TABLE`, `ALTER TABLE ... ADD CONSTRAINT`, `CREATE INDEX`, and `CREATE TRIGGER` lack `IF NOT EXISTS` / `DROP IF EXISTS`; only `CREATE OR REPLACE FUNCTION` in `007`–`010` is re-runnable).

### `001_initial_schema.sql` — Identity Foundation
- **Intended Purpose:** Create citizen, staff, and admin identity tables with single-active Superior Admin enforcement.
- **Tables Created:**
  - `citizen_accounts` (`citizen_id UUID PK`, `full_name VARCHAR(150)`, `email VARCHAR(255)`, `password_hash TEXT`, `account_status VARCHAR(30) DEFAULT 'ACTIVE'`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`)
  - `staff_accounts` (`staff_id UUID PK`, `employee_id VARCHAR(50) UNIQUE`, `full_name VARCHAR(150)`, `official_email VARCHAR(255)`, `mobile_number VARCHAR(15)`, `password_hash TEXT`, `role VARCHAR(20)`, `account_status VARCHAR(30) DEFAULT 'PENDING_VERIFICATION'`, `created_at`, `updated_at`)
  - `admin_profiles` (`admin_id UUID PK FK -> staff_accounts(staff_id) ON DELETE RESTRICT`, `admin_type VARCHAR(30)`, `department_id UUID`, `is_active BOOLEAN DEFAULT TRUE`, `created_at`)
- **Indexes & Constraints:** `uq_citizen_email_lower`, `uq_staff_email_lower`, `chk_admin_department` (`SUPERIOR_ADMIN` requires `department_id IS NULL`; `DEPARTMENT_ADMIN` requires `department_id IS NOT NULL`), partial unique index `uq_single_active_superior_admin` (`WHERE admin_type = 'SUPERIOR_ADMIN' AND is_active = TRUE`).
- **Dependencies:** None (earlier); `admin_profiles.department_id` FK added in `002`; role/profile triggers added in `007`.
- **Issues / Risks:**
  - `admin_profiles` has no check ensuring `staff_accounts.account_status = 'ACTIVE'` when `admin_profiles.is_active = TRUE`.
  - `uq_single_active_superior_admin` enforces *at most* one active Superior Admin, not *at least* one.
- **Idempotent / Safe on Existing DB:** No / No.

### `002_administration.sql` — Government Administration
- **Intended Purpose:** Create districts, departments, institutions, designations, and link `admin_profiles.department_id`.
- **Tables Created:** `districts`, `departments` (FK `district_id`), `institutions` (FK `department_id`), `designations` (FK `department_id`, `hierarchy_level INTEGER > 0`).
- **Modified:** `admin_profiles` (`fk_admin_department` -> `departments(department_id) ON DELETE RESTRICT`).
- **Indexes & Constraints:** `uq_district_name_state`, `uq_department_code_per_district`, `uq_department_name_per_district`, `uq_institution_code_per_department`, `uq_institution_name_per_department`, `uq_designation_per_department`, plus supporting FK indexes (`idx_departments_district`, `idx_institutions_department`, `idx_designations_department`, `idx_admin_profiles_department`).
- **Dependencies:** `001` (`admin_profiles`).
- **Issues / Risks:** If `institutions.department_id` or `designations.department_id` is ever updated, existing `officer_profiles` rows are not re-validated for department consistency.
- **Idempotent / Safe on Existing DB:** No / No.

### `003_officer_hierarchy.sql` — Officer Profiles & Reporting Hierarchy
- **Intended Purpose:** Create `officer_profiles` and `staff_reporting_lines`.
- **Tables Created:**
  - `officer_profiles` (`officer_id UUID PK FK -> staff_accounts`, `department_id FK -> departments`, `institution_id FK -> institutions`, `designation_id FK -> designations`, `verification_status VARCHAR(30) DEFAULT 'PENDING'` in `('PENDING','VERIFIED','REJECTED')`, `created_at`, `updated_at`)
  - `staff_reporting_lines` (`reporting_line_id UUID PK`, `subordinate_officer_id FK -> officer_profiles`, `supervisor_officer_id FK -> officer_profiles`, `effective_from DATE DEFAULT CURRENT_DATE`, `effective_until DATE`, `is_active BOOLEAN DEFAULT TRUE`, `created_at`)
- **Constraints & Indexes:** `chk_no_self_reporting`, `chk_reporting_dates` (`effective_until IS NULL OR effective_until >= effective_from`), partial unique index `uq_active_reporting_subordinate` (`WHERE is_active = TRUE`), `idx_officer_department`, `idx_officer_institution`, `idx_officer_designation`, `idx_reporting_supervisor`.
- **Dependencies:** `001` (`staff_accounts`), `002` (`departments`, `institutions`, `designations`). Required by `004`, `005`, `007`, `008`, `010`.
- **Issues / Risks:**
  - **History Discrepancy:** File was 0 bytes in workspace and later populated by the user, but `officer_profiles` and `staff_reporting_lines` already existed in `incursion_dev` (including triggers from `007`, `008`, `010`).
  - No constraint prevents `is_active = TRUE` when `effective_until < CURRENT_DATE`, or `is_active = FALSE` with `effective_until IS NULL`.
- **Idempotent / Safe on Existing DB:** No / **Failed on `incursion_dev`** (`officer_profiles` already exists).

### `004_grievance_categories.sql` — Grievance Categories
- **Intended Purpose:** Define department-specific grievance categories and officer-category mappings.
- **Tables Created:**
  - `grievance_categories` (`category_id UUID PK`, `department_id FK -> departments`, `category_name VARCHAR(150)`, `description TEXT`, `default_sla_hours INTEGER > 0`, `status`, `created_at`, `updated_at`)
  - `officer_categories` (`(officer_id, category_id) PK`, `assigned_at`, `assigned_by FK -> staff_accounts`)
- **Indexes:** `uq_category_name_per_department`, `idx_categories_department`, `idx_officer_categories_category`.
- **Dependencies:** `001` (`staff_accounts`), `002` (`departments`), `003` (`officer_profiles`).
- **Issues / Risks:** `assigned_by` is nullable and not restricted to active `ADMIN` / authorized staff.
- **Idempotent / Safe on Existing DB:** No / No.

### `005_grievance_workflow.sql` — Grievance Workflow
- **Intended Purpose:** Create core grievance, assignment history, and resolution tables.
- **Tables Created:**
  - `grievances` (`grievance_id UUID PK`, `tracking_number BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE`, `citizen_id FK`, `department_id FK`, `category_id FK`, `subject`, `description`, `district_id FK`, `location_details`, `status` in `('SUBMITTED','UNDER_REVIEW','IN_PROGRESS','RESOLUTION_SUBMITTED','DISPUTED','CLOSED','REJECTED')`, `priority` in `('LOW','NORMAL','HIGH','URGENT')`, `submitted_at`, `updated_at`, `closed_at`)
  - `grievance_assignments` (`assignment_id UUID PK`, `grievance_id FK`, `officer_id FK`, `assigned_by FK -> staff_accounts`, `assignment_reason`, `assigned_at`, `unassigned_at`, `is_active`)
  - `grievance_resolutions` (`resolution_id UUID PK`, `grievance_id FK`, `submitted_by FK -> officer_profiles`, `resolution_details`, `submitted_at`, `citizen_response` in `('PENDING','ACCEPTED','DISPUTED')`, `citizen_response_details`, `citizen_responded_at`)
- **Indexes & Constraints:** `uq_one_active_assignment_per_grievance` (`WHERE is_active = TRUE`), status/response/trim checks.
- **Dependencies:** `001`, `002`, `003`, `004`.
- **Issues / Risks:**
  - `grievances.district_id` is not validated to match `departments.district_id` (allows cross-district mismatch!).
  - `grievance_assignments` allows assigning officers to `CLOSED` or `REJECTED` grievances.
  - `assigned_by` is not checked to be an active `ADMIN` (or authorized supervisor) for that department.
- **Idempotent / Safe on Existing DB:** No / No.

### `006_evidence_audit.sql` — Evidence & Audit Logs
- **Intended Purpose:** Store file evidence metadata (no BLOBs), grievance status history, and general audit logs.
- **Tables Created:** `grievance_evidence`, `grievance_status_history`, `audit_logs`.
- **Constraints & Indexes:** XOR checks ensuring either citizen or staff uploader/actor (`uploaded_by_citizen` XOR `uploaded_by_staff`, `changed_by_citizen` XOR `changed_by_staff`, `actor_citizen_id` XOR `actor_staff_id`). `storage_key TEXT NOT NULL UNIQUE`, `file_size_bytes > 0`, `scan_status` in `('PENDING','CLEAN','REJECTED')`.
- **Dependencies:** `001`, `005`.
- **Issues / Risks:**
  - **No uploader authorization:** Any citizen or staff account can attach evidence to any grievance.
  - **No append-only protection on `audit_logs` or `grievance_status_history`:** `UPDATE`/`DELETE` are not blocked.
  - **`audit_logs` XOR constraint blocks system/background actors** (e.g., automated SLA escalation jobs).
  - Missing `sha256_checksum` / `deleted_at` / retention metadata on `grievance_evidence`.
- **Idempotent / Safe on Existing DB:** No / No.

### `007_integrity_constraints.sql` — Integrity Triggers
- **Intended Purpose:** Enforce role/profile consistency, department consistency, and cycle-free reporting lines.
- **Functions & Triggers:**
  1. `validate_officer_profile()` -> `trg_validate_officer_profile` (`BEFORE INSERT OR UPDATE ON officer_profiles`)
  2. `validate_admin_profile()` -> `trg_validate_admin_profile` (`BEFORE INSERT OR UPDATE ON admin_profiles`)
  3. `validate_staff_role_change()` -> `trg_validate_staff_role_change` (`BEFORE UPDATE OF role ON staff_accounts`)
  4. `validate_grievance_department_category()` -> `trg_validate_grievance_department_category` (`BEFORE INSERT OR UPDATE OF department_id, category_id ON grievances`)
  5. `validate_grievance_assignment_department()` -> `trg_validate_grievance_assignment_department` (`BEFORE INSERT OR UPDATE OF grievance_id, officer_id ON grievance_assignments`)
  6. `validate_officer_category_department()` -> `trg_validate_officer_category_department` (`BEFORE INSERT OR UPDATE ON officer_categories`)
  7. `validate_reporting_line()` -> `trg_validate_reporting_line` (`BEFORE INSERT OR UPDATE ON staff_reporting_lines`)
- **Dependencies:** `001`–`005`.
- **Issues / Risks:**
  - **Parent-table `department_id` updates are unguarded:** Updating `officer_profiles.department_id`, `grievance_categories.department_id`, `institutions.department_id`, or `designations.department_id` breaks department consistency on existing child rows.
  - **Concurrent race conditions:** Under `READ COMMITTED`, concurrent `INSERT`s into `staff_reporting_lines` (`A->B` and `B->A`) can both pass `validate_reporting_line()` and create a cycle. Similarly, `validate_officer_profile` / `validate_admin_profile` / `validate_staff_role_change` do not lock `staff_accounts` (`FOR SHARE`/`FOR UPDATE`).
- **Idempotent / Safe on Existing DB:** No (`CREATE TRIGGER` fails if trigger exists).

### `008_workflow_lifecycle.sql` — `updated_at` & Status State Machine
- **Intended Purpose:** Auto-update `updated_at` timestamps and enforce valid grievance status transitions.
- **Functions & Triggers:**
  - `set_updated_at()` applied to `citizen_accounts`, `staff_accounts`, `districts`, `departments`, `institutions`, `designations`, `officer_profiles`, `grievance_categories`.
  - `validate_grievance_status_transition()` -> `trg_validate_grievance_status_transition` (`BEFORE UPDATE OF status ON grievances`).
- **Dependencies:** `001`–`005`.
- **Issues / Risks:**
  - **Missing `set_updated_at()` on `grievances`:** Non-status updates (`subject`, `description`, `priority`, `department_id`, etc.) do not refresh `grievances.updated_at`.
  - **No `IN_PROGRESS` assignment check:** A grievance can transition to `IN_PROGRESS` with no active `grievance_assignments` row.
  - **Direct `CLOSED`/`DISPUTED` bypass:** Nothing prevents `UPDATE grievances SET status = 'CLOSED'` directly without a citizen `ACCEPTED` response in `grievance_resolutions`.
- **Idempotent / Safe on Existing DB:** No.

### `009_history_resolution_validation.sql` — History & Resolution Workflow
- **Intended Purpose:** Auto-record grievance status history, validate resolution submission & citizen response, and sync resolution response back to `grievances.status`.
- **Functions & Triggers & Indexes:**
  - `record_initial_grievance_status()` (`AFTER INSERT ON grievances`)
  - `record_grievance_status_change()` (`AFTER UPDATE OF status ON grievances`) — requires `app.actor_citizen_id` XOR `app.actor_staff_id`.
  - `validate_resolution_submission()` (`BEFORE INSERT ON grievance_resolutions`) — checks status in `('IN_PROGRESS','DISPUTED')` and active assigned officer.
  - `validate_citizen_resolution_response()` (`BEFORE UPDATE ON grievance_resolutions`) — checks `app.actor_citizen_id = grievances.citizen_id`.
  - `apply_citizen_resolution_response()` (`AFTER UPDATE OF citizen_response ON grievance_resolutions`) — updates `grievances.status` to `CLOSED` or `DISPUTED`.
  - `uq_one_pending_resolution_per_grievance` (`WHERE citizen_response = 'PENDING'`).
- **Dependencies:** `005`, `006`, `008`.
- **Issues / Risks:**
  - **Critical Workflow Break:** `validate_resolution_submission()` allows inserting a resolution when `grievances.status IN ('IN_PROGRESS', 'DISPUTED')`, **but no trigger updates `grievances.status` to `'RESOLUTION_SUBMITTED'`**. If the caller does not manually update `grievances.status` to `'RESOLUTION_SUBMITTED'` before the citizen responds, `apply_citizen_resolution_response()` attempts `IN_PROGRESS -> CLOSED`, which `008` rejects!
  - **Actor Authorization Gap:** `record_grievance_status_change()` only checks that `app.actor_citizen_id` XOR `app.actor_staff_id` is non-null—it does **not** verify that the actor exists, is active, or has permission for the transition (e.g., any citizen UUID could be set to move a grievance to `IN_PROGRESS` or `REJECTED`).
- **Idempotent / Safe on Existing DB:** No.

### `010_officer_eligibility.sql` — Officer Eligibility
- **Intended Purpose:** Ensure only `ACTIVE`, `VERIFIED` officers with `role = 'OFFICER'` can be assigned grievances, participate in active reporting lines, or submit resolutions.
- **Functions & Triggers:**
  - `validate_officer_assignment_eligibility()` (`BEFORE INSERT OR UPDATE OF officer_id, is_active ON grievance_assignments WHEN (NEW.is_active = TRUE)`)
  - `validate_reporting_officer_eligibility()` (`BEFORE INSERT OR UPDATE OF subordinate_officer_id, supervisor_officer_id, is_active ON staff_reporting_lines`)
  - `validate_resolution_officer_eligibility()` (`BEFORE INSERT ON grievance_resolutions`)
- **Dependencies:** `001`, `003`, `005`.
- **Issues / Risks:**
  - **Type Mismatch:** `v_verification_status VARCHAR(20)` vs `officer_profiles.verification_status VARCHAR(30)` in `003`.
  - **Suspension / Revocation Drift:** Suspending/deactivating an officer in `staff_accounts` or setting `verification_status = 'REJECTED'` in `officer_profiles` does **not** deactivate or flag their existing active `grievance_assignments` or `staff_reporting_lines`.
- **Idempotent / Safe on Existing DB:** No.

---

## 4. Live PostgreSQL Database Audit (Phase C)

### Connection Status
- Attempted read-only connection: `psql -w -h 127.0.0.1 -U postgres -d incursion_dev -c "SELECT version();"`
- **Result:** Failed with `fe_sendauth: no password supplied` (no `%APPDATA%\postgresql\pgpass.conf` or `PGPASSWORD` configured).

### Confirmed Live Observations (`incursion_dev`)
Per confirmed inspection prior to this audit:
1. **Table `officer_profiles`** exists in `incursion_dev` with columns `officer_id (UUID PK)`, `department_id (UUID NOT NULL)`, `institution_id (UUID NOT NULL)`, `designation_id (UUID NOT NULL)`, `verification_status (VARCHAR(30) NOT NULL DEFAULT 'PENDING')`, `created_at (TIMESTAMPTZ NOT NULL)`, `updated_at (TIMESTAMPTZ NOT NULL)`, FKs to `staff_accounts`, `departments`, `institutions`, `designations`, indexes `idx_officer_department`, `idx_officer_designation`, `idx_officer_institution`, and triggers `trg_officer_profiles_updated_at` (from `008`) and `trg_validate_officer_profile` (from `007`).
2. **Table `staff_reporting_lines`** exists in `incursion_dev` with columns `reporting_line_id (UUID PK)`, `subordinate_officer_id (UUID NOT NULL)`, `supervisor_officer_id (UUID NOT NULL)`, `effective_from (DATE NOT NULL)`, `effective_until (DATE)`, `is_active (BOOLEAN NOT NULL)`, `created_at (TIMESTAMPTZ NOT NULL)`, constraints for no self-reporting, date ordering, and one active line per subordinate, plus triggers `trg_validate_reporting_line` (from `007`) and `trg_validate_reporting_officer_eligibility` (from `010`).

### Unverified Live Objects (Requires Interactive `psql` Inspection)
Because live query execution was blocked by missing password auth, the following could **not** be directly verified in `incursion_dev`:
- Exact definitions and existence of all other tables (`001`, `002`, `004`, `005`, `006`) and non-public schemas.
- Whether `009` triggers (`record_initial_grievance_status`, `record_grievance_status_change`, etc.) and `008` `trg_validate_grievance_status_transition` are present.
- Exact `CHECK` constraint expressions, `pgcrypto`/`pg_trgm` extensions, sequences, views, row counts, and table/schema ownership & `GRANT` permissions.
- Whether any ad-hoc `schema_migrations` or untracked objects exist.

---

## 5. Migration Reconciliation Matrix (Phase F)

> **Classification Rule:** Migrations are not marked `APPLIED` unless their full definition is verified against `incursion_dev`. Because live `psql` access failed on authentication, migrations whose objects were not directly inspected are marked `UNKNOWN` or `PARTIALLY APPLIED` based on confirmed evidence.

| Migration | Intended Changes | Actual Database State | Status | Discrepancies | Recommended Action |
|---|---|---|---|---|---|
| `001_initial_schema.sql` | `citizen_accounts`, `staff_accounts`, `admin_profiles`, `uq_single_active_superior_admin` | `staff_accounts` confirmed referenced by `officer_profiles` FK; rest unverified | `UNKNOWN` | Cannot verify exact columns/constraints without live query | Inspect live schema; include in baseline |
| `002_administration.sql` | `districts`, `departments`, `institutions`, `designations`, `fk_admin_department` | `departments`, `institutions`, `designations` confirmed referenced by `officer_profiles` FKs; `districts` & `fk_admin_department` unverified | `UNKNOWN` | Cannot verify `fk_admin_department` or indexes without live query | Inspect live schema; include in baseline |
| `003_officer_hierarchy.sql` | `officer_profiles`, `staff_reporting_lines`, 4 indexes, 1 partial unique index | Both tables, FKs, constraints, and 3 `officer_profiles` indexes confirmed present; `idx_reporting_supervisor` unverified | `PARTIALLY APPLIED` (or `UNKNOWN` origin) | File was 0 bytes on disk, later populated by user; tables already existed before user ran `003` | Do **not** re-run `003`; diff live DDL against `003` and baseline |
| `004_grievance_categories.sql` | `grievance_categories`, `officer_categories` | Unverified (no live DB access) | `UNKNOWN` | None observed in SQL, but unverified in `incursion_dev` | Inspect live schema; include in baseline |
| `005_grievance_workflow.sql` | `grievances`, `grievance_assignments`, `grievance_resolutions` | Unverified (no live DB access) | `UNKNOWN` | Missing district-department consistency check & assignment status guard | Inspect live schema; baseline + corrective migration |
| `006_evidence_audit.sql` | `grievance_evidence`, `grievance_status_history`, `audit_logs` | Unverified (no live DB access) | `UNKNOWN` | Missing uploader auth, append-only audit guard, system actor support | Inspect live schema; baseline + corrective migration |
| `007_integrity_constraints.sql` | 7 validation functions & triggers | `trg_validate_officer_profile` & `trg_validate_reporting_line` confirmed present; 5 others unverified | `PARTIALLY APPLIED` | Trigger presence proves `007` ran at least partially, despite `003` being empty on disk | Inspect all triggers in `pg_trigger`; baseline + corrective migration |
| `008_workflow_lifecycle.sql` | 8 `updated_at` triggers + `trg_validate_grievance_status_transition` | `trg_officer_profiles_updated_at` confirmed present; others unverified | `PARTIALLY APPLIED` | Missing `set_updated_at()` on `grievances` | Inspect `pg_trigger`; baseline + corrective migration |
| `009_history_resolution_validation.sql` | Status history & resolution triggers + `uq_one_pending_resolution_per_grievance` | Unverified (no live DB access) | `UNKNOWN` | Missing auto-transition to `RESOLUTION_SUBMITTED` & actor authorization | Inspect `pg_trigger`; baseline + corrective migration |
| `010_officer_eligibility.sql` | 3 officer eligibility triggers | `trg_validate_reporting_officer_eligibility` confirmed present; 2 others unverified | `PARTIALLY APPLIED` | `VARCHAR(20)` vs `VARCHAR(30)` mismatch; no suspension cascade | Inspect `pg_trigger`; baseline + corrective migration |

**Untraced Objects:** None confirmed yet, though `officer_profiles` and `staff_reporting_lines` existed in `incursion_dev` before `003_officer_hierarchy.sql` was populated in the workspace.

---

## 6. Business-Rule Verification (Phase D)

| Business Requirement | Schema Enforcement Status | Gap / Finding |
|---|---|---|
| 3 top-level roles (`CITIZEN`, `OFFICER`, `ADMIN`) & separate citizen/staff tables | **Enforced** (`001`) | `citizen_accounts` and `staff_accounts` are separate; `staff_accounts.role IN ('OFFICER','ADMIN')`. |
| Citizen login via unique email; unique staff official email | **Enforced** (`001`) | Case-insensitive unique indexes `uq_citizen_email_lower` and `uq_staff_email_lower`. |
| Exactly one active Superior Admin; no department | **Partially Enforced** (`001`) | `chk_admin_department` + `uq_single_active_superior_admin` enforce *at most* one; nothing prevents deactivating the last one or having `is_active = TRUE` on a `SUSPENDED` staff account. |
| Department Admin manages only assigned department; cannot create/promote admins | **Not Enforced at DB** | `001` links `department_id`, but no DB or backend logic yet restricts Department Admin scope or admin provisioning. |
| Officer has 1 department, institution, designation, <=1 active supervisor | **Enforced** (`003`, `007`) | `officer_profiles` + `uq_active_reporting_subordinate`. Gaps on parent `department_id` updates and concurrent cycle checks. |
| Grievance lifecycle & department-specific categories | **Partially Enforced** (`004`, `005`, `008`, `009`) | State machine exists (`008`), but resolution insert (`009`) does not advance status to `RESOLUTION_SUBMITTED`, and direct `CLOSED` updates bypass citizen acceptance. |
| Multi-district support & synthetic Amravati seed data | **Schema Ready / Seeds Missing** | `districts` table supports multiple districts (`002`), but `grievances.district_id` is not checked against `departments.district_id`, and `database/seeds/` is empty. |

---

## 7. Security Audit (Phase E)

1. **Authentication & Authorization (`001`, `008`, `009`)**
   - **Critical — Weak Actor Enforcement:** `record_grievance_status_change()` (`009`) only checks that `app.actor_citizen_id` XOR `app.actor_staff_id` is non-null. It does **not** verify that the actor exists, is `ACTIVE`, or has role/department authority for that transition.
   - **Critical — Direct Closure Bypass:** Any caller setting `app.actor_staff_id` can `UPDATE grievances SET status = 'CLOSED'` from `RESOLUTION_SUBMITTED` without a citizen `ACCEPTED` response in `grievance_resolutions`.
   - **High — Assignment Actor Unchecked:** `grievance_assignments.assigned_by` (`005`) allows any `staff_id` (even `PENDING_VERIFICATION`, `SUSPENDED`, `REJECTED`, or another department's admin).
   - **Backend Contract:** The teammate implementing auth must set PostgreSQL transaction-local GUCs (`SET LOCAL app.actor_citizen_id = '...'` or `SET LOCAL app.actor_staff_id = '...'`) inside authenticated transactions, and the backend must enforce RBAC/department scoping before issuing writes.

2. **Officer Hierarchy (`003`, `007`, `010`)**
   - **High — Suspension / Revocation Drift:** Suspending an officer in `staff_accounts` or rejecting them in `officer_profiles` leaves existing active `grievance_assignments` and `staff_reporting_lines` active.
   - **High — Department Transfer Drift:** Updating `officer_profiles.department_id` leaves existing `grievance_assignments`, `officer_categories`, and `staff_reporting_lines` pointing across departments.

3. **Evidence & Audit (`006`)**
   - **High — Missing Uploader Authorization:** `grievance_evidence` does not verify that `uploaded_by_citizen` owns the grievance or `uploaded_by_staff` belongs to the grievance's department / is active.
   - **High — Mutable Audit Logs:** `audit_logs` and `grievance_status_history` allow `UPDATE` and `DELETE`; no append-only trigger or hash-chaining exists.
   - **Medium — System Actors Blocked:** `audit_logs` XOR constraint rejects automated system events (e.g., SLA breach/escalation).

---

## 8. Missing Database Components

1. **Migration Tracking Table:** No `alembic_version` or `schema_migrations` table.
2. **SLA & Escalation Schema:** No `sla_policies`, `grievance_sla_tracking` (deadlines, breach timestamps), or `sla_escalations` tables (only `default_sla_hours` on `grievance_categories`), despite `backend/sla/` and `Frontend/admin/system_sla_settings.html` requiring them.
3. **Notifications Schema:** No `notifications` or `notification_deliveries` tables (despite `backend/routes/notification.py` and `backend/services/notification_services.py`).
4. **Tamper-Evident Audit / Ledger:** Frontend (`blockchain_ledger.html`, `system_sla_settings.html`) expects immutable hash-anchoring; `audit_logs` currently has no `prev_hash` / `record_hash` or immutability trigger.
5. **Synthetic Development Seeds:** `database/seeds/` is empty; no synthetic Amravati district seed script exists.

---

## 9. Architectural Weaknesses (Concurrency & Reliability)

- **Concurrent Cycle Race (`007`):** `validate_reporting_line()` uses `WITH RECURSIVE` under default `READ COMMITTED` without locking `officer_profiles` rows in deterministic order—two concurrent transactions (`A->B` and `B->A`) can both succeed and create a reporting cycle.
- **Role/Profile Race (`007`):** `validate_officer_profile()`, `validate_admin_profile()`, and `validate_staff_role_change()` read `staff_accounts` / profile tables without `FOR UPDATE`/`FOR SHARE`, allowing concurrent role change + profile insert anomalies.
- **Resolution State Desync (`008`, `009`):** Inserting into `grievance_resolutions` does not atomically transition `grievances.status` to `RESOLUTION_SUBMITTED`.
- **Missing `updated_at` Trigger on `grievances` (`008`):** Only status changes update `grievances.updated_at`.
- **District-Department Mismatch (`005`):** `grievances.district_id` is not validated against `departments.district_id`.

---

## 10. Recommended Corrections

1. **Fix Resolution Workflow (`009`):** In an `AFTER INSERT` trigger on `grievance_resolutions` (or enforced transactional service), transition `grievances.status` to `'RESOLUTION_SUBMITTED'` automatically, and block direct `UPDATE grievances SET status = 'CLOSED'` unless triggered by `apply_citizen_resolution_response()` (e.g., via a transaction-local internal flag).
2. **Enforce Actor & District Consistency:** Validate `grievances.district_id = departments.district_id`; guard `staff_accounts.account_status` / `officer_profiles.department_id` updates against active assignments and reporting lines; restrict `grievance_evidence` uploaders.
3. **Add Concurrency Locking:** Use `SELECT ... FROM officer_profiles WHERE officer_id IN (...) ORDER BY officer_id FOR UPDATE` in `validate_reporting_line()`, and `FOR SHARE` on `staff_accounts` in profile/role triggers.
4. **Harden Audit & Add Missing Modules:** Make `audit_logs` and `grievance_status_history` append-only (`BEFORE UPDATE OR DELETE` raise exception), allow `SYSTEM` actor type in `audit_logs`, and add SLA tracking + notifications tables.
5. **Fix `010` Variable Width & `008` Trigger:** Change `v_verification_status` from `VARCHAR(20)` to `officer_profiles.verification_status%TYPE`, and add `trg_grievances_updated_at` (`BEFORE UPDATE`).

---

## 11. Migration Strategy Comparison (Phase G)

| Criterion | Strategy A: Repair `001`–`010` History | Strategy B: Verified Baseline (Recommended) | Strategy C: Rebuild Dev DB |
|---|---|---|---|
| **Data Safety** | Medium (re-running partial `001`–`010` risks errors/drift) | **High** (preserves `incursion_dev` intact) | Low (destructive; requires verified backup) |
| **Complexity** | High (must manually reconcile which parts of `001`–`010` ran) | **Medium** (dump live schema, stamp Alembic baseline, add corrective migrations) | Low short-term, High if data exists |
| **Migration Reliability** | Low (no tracking table; `003`–`010` partially applied) | **High** (Alembic `alembic_version` tracks every revision) | High for clean DB only |
| **Future Maintenance** | Poor (ambiguous `001`–`010` state for teammates) | **Excellent** (single source of truth in SQLAlchemy + Alembic) | Good |
| **Production Readiness** | Low | **High** | High |
| **Risk of Breaking App** | Medium | **Low** | High if live state is lost |

**Recommended Strategy:** **Strategy B — Establish a Verified Baseline** using **Alembic + SQLAlchemy** (aligned with the Python backend scaffold in `backend/`, `database/models.py`, `database/database.py`).  
**Justification:** `incursion_dev` is already partially populated (`officer_profiles`, `staff_reporting_lines`, and triggers from `007`, `008`, `010` exist), `001`–`010` are non-idempotent and untracked in Git, and Strategy B preserves existing state while establishing deterministic, team-wide migration tracking.

---

## 12. Recommended Implementation Roadmap

1. **Interactive Live Schema Capture:** Run `pg_dump -h 127.0.0.1 -U postgres -d incursion_dev --schema-only` and catalog queries interactively to capture the exact live DDL.
2. **Git & Environment Hygiene:** Add `.gitignore` (ignoring `.env`, `__pycache__/`, `.venv/`), `.env.example`, and `requirements.txt` / `pyproject.toml` (`sqlalchemy`, `psycopg[binary]`, `alembic`, `pytest`, `pydantic-settings`).
3. **Alembic Baseline:** Archive/document `001`–`010` as pre-baseline SQL, initialize Alembic, create `0001_baseline` matching the verified `incursion_dev` schema, and `alembic stamp head` on `incursion_dev`.
4. **Corrective Migrations:** Create `0002_workflow_security_fixes` (fixing Section 10 items 1–5) and `0003_sla_notifications_audit_hardening` (SLA, notifications, append-only audit).
5. **Models, Config & Synthetic Seeds:** Implement `config/config.py`, `database/database.py`, `database/models.py`, and synthetic Amravati seed scripts in `database/seeds/`.
6. **Automated Test Suite:** Implement `tests/` against a dedicated `incursion_test` database covering all 16 required test scenarios.

---

## 13. Prioritized Issues Summary

| Severity | Issue | Reference |
|---|---|---|
| **Critical** | Status change trigger only checks actor presence, not authorization/role/ownership | `009_history_resolution_validation.sql` (`record_grievance_status_change`) |
| **Critical** | Submitting a resolution does not transition `grievances.status` to `RESOLUTION_SUBMITTED`, breaking citizen acceptance | `009_history_resolution_validation.sql` (`validate_resolution_submission`, `apply_citizen_resolution_response`) |
| **Critical** | Direct `UPDATE grievances SET status = 'CLOSED'` bypasses citizen resolution acceptance | `008_workflow_lifecycle.sql` (`validate_grievance_status_transition`) |
| **Critical** | No migration tracking table; `003`–`010` partially/inconsistently applied vs repo | `database/migrations/` & `incursion_dev` |
| **High** | Concurrent reporting-line cycle race condition under `READ COMMITTED` | `007_integrity_constraints.sql` (`validate_reporting_line`) |
| **High** | Officer suspension/revocation or department transfer leaves active assignments/reporting lines | `007_integrity_constraints.sql`, `010_officer_eligibility.sql` |
| **High** | `grievance_evidence` lacks uploader ownership/department authorization; `audit_logs` is mutable | `006_evidence_audit.sql` |
| **High** | `grievance_assignments.assigned_by` not validated as active authorized admin | `005_grievance_workflow.sql` |
| **Medium** | `grievances.district_id` not validated against `departments.district_id` | `005_grievance_workflow.sql` |
| **Medium** | Missing `set_updated_at()` on `grievances`; `audit_logs` blocks system actors | `008_workflow_lifecycle.sql`, `006_evidence_audit.sql` |
| **Medium** | Missing SLA tracking, notifications, and synthetic Amravati seed data | `database/seeds/`, `backend/sla/`, `backend/routes/notification.py` |
| **Low** | `v_verification_status VARCHAR(20)` vs `VARCHAR(30)` column width | `010_officer_eligibility.sql` vs `003_officer_hierarchy.sql` |
| **Low** | No constraint tying `staff_reporting_lines.is_active` to `effective_until` | `003_officer_hierarchy.sql` |

---

## 14. Unverified Assumptions & Limitations

- **Live `incursion_dev` Inspection Blocked:** Non-interactive `psql -w -h 127.0.0.1 -U postgres -d incursion_dev` failed with `fe_sendauth: no password supplied`. Consequently, all tables outside `officer_profiles` and `staff_reporting_lines`, exact row counts, extensions, sequences, views, non-public schemas, and ownership/permissions in `incursion_dev` remain **unverified**.
- **Auth Integration Contract:** Because `backend/` files are 0 bytes, the session-actor mechanism (`app.actor_citizen_id` / `app.actor_staff_id`) is inferred from `009_history_resolution_validation.sql` and must be coordinated with the teammate implementing authentication.
