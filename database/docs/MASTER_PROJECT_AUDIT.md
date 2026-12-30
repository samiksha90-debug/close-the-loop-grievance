# INCURSION — MASTER PROJECT AUDIT

**Date:** 2026-12-31  
**Branch:** `database` (HEAD: `c7e9eeb`)  
**Environment:** Windows 11, Python 3.14.7 (`.venv`), PostgreSQL 19 (`incursion_dev`)

---

## 1. Repository Inventory

| Path | Status | Details |
|---|---|---|
| `.gitignore`, `.env.example`, `requirements.txt`, `.venv/` | **Implemented (Stage 1)** | Python 3.14.7 venv with `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pydantic`, `pydantic-settings`, `psycopg[binary]`, `pytest`, `httpx`. |
| `config/config.py` | **0 bytes (Empty)** | Needs `pydantic-settings` configuration. |
| `database/database.py`, `database/models.py`, `database/schema.sql` | **0 bytes (Empty)** | Needs SQLAlchemy 2.x engine/session and ORM models. |
| `database/migrations/001`–`010` | **Historical SQL (Untracked)** | 10 non-idempotent SQL files matching `live_schema_baseline.sql`. Must be preserved read-only. |
| `database/docs/` | **Populated (Untracked)** | `live_schema_baseline.sql`, `DATABASE_RECONCILIATION_AUDIT.md`, `DATABASE_ARCHITECTURE_BLUEPRINT.md`, `MIGRATION_IMPLEMENTATION_ROADMAP.md`, `STAGE_1_REPOSITORY_ENVIRONMENT_REPORT.md`. |
| `database/seeds/` | **Empty Directory** | Needs synthetic Amravati district seed scripts. |
| `backend/` (17 `.py` files across 8 subdirs) | **0 bytes (Empty)** | Stubs for `audit`, `evidence`, `grievance`, `routes`, `routing`, `security`, `services`, `sla`. |
| `tests/` (6 `.py` files) | **0 bytes (Empty)** | Stubs for `test_audit`, `test_auth`, `test_grievance`, `test_routing`, `test_sla`, `test_verification`. |
| `Frontend/` (24 `.html` files) | **Static UI Prototypes** | Tailwind HTML screens (`admin/`, `citizen/`, `officer/`, `login_registration*.html`) with local DOM scripts only; no API integration. |
| `README.md` | **1 line** | Only `# close-the-loop-grievance`. |

---

## 2. Key Architectural & Security Findings

1. **Database Baseline & Migration Tracking:** `live_schema_baseline.sql` confirms 17 tables, 17 PL/pgSQL functions, and 24 triggers exist in `incursion_dev`, with no `alembic_version` table.
2. **Workflow & Security Defects in `001`–`010`:**
   - `grievance_resolutions` insert does not transition `grievances.status` to `RESOLUTION_SUBMITTED`.
   - Direct `UPDATE grievances SET status = 'CLOSED'` can bypass citizen acceptance.
   - `record_grievance_status_change()` trusts `app.actor_*` GUCs without verifying actor existence/role/scope.
   - Concurrent `staff_reporting_lines` inserts can create cycles under `READ COMMITTED`.
   - Officer suspension/department transfer leaves active assignments/reporting lines.
   - `grievance_evidence` lacks uploader authorization; `audit_logs` is mutable and blocks system actors.
   - Missing SLA tracking and notification tables.
3. **Additional Dependencies Needed Later:** `PyJWT`, `argon2-cffi` (or `pwdlib[argon2]`), and `python-multipart` will be needed for JWT auth, password hashing, and multipart file uploads in Stage 13.
4. **Git Tracking Risk:** `database/migrations/` and `database/docs/` are untracked in Git; they must not be cleaned/reset.

---

## 3. Sequential Implementation Plan (Stages 1–15)

- **Stage 1:** Repository & environment hygiene — **COMPLETE**
- **Stage 2:** Database configuration & engine (`config/config.py`, `database/database.py`)
- **Stage 3:** SQLAlchemy 2.x models (`database/models/*.py` + `database/models.py`)
- **Stage 4:** Alembic baseline (`0001_baseline` validated on `incursion_test`)
- **Stages 5–9:** Corrective & feature migrations (`0002`–`0006`)
- **Stages 10–12:** Synthetic Amravati seeds, DB tests, and documentation
- **Stages 13–15:** Backend APIs, Frontend integration, and production-readiness review
