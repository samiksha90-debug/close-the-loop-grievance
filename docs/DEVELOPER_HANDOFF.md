# Incursion — Developer Handoff Guide

**Repository:** `close-the-loop-grievance`  
**Branch:** `database`  
**Handoff Date:** 2026-12-31

---

## 1. Component Status Summary

### Completed & Unit/API Verified
- **Environment & Hygiene:** `.gitignore`, `.env.example`, `requirements.txt`, `pytest.ini`, Python 3.14.7 `.venv`.
- **Configuration & DB Engine:** `config/config.py` (`pydantic-settings`), `database/database.py` (SQLAlchemy 2.x pooling, `ActorContext`, parameterized `set_actor_context()`, `check_database_health()`).
- **ORM Models:** 23 SQLAlchemy 2.x models (`database/orm/*.py`, re-exported in `database/models.py`), verified via `configure_mappers()`.
- **Backend Services & Routes (`backend/`):** 33 OpenAPI routes across `auth`, `citizen`, `officer`, `admin`, `grievance`, `notification`, `/health`, and `/portal`, with Argon2id + JWT auth, RBAC dependencies, workflow state machine, routing, local evidence storage + SHA-256 verification, SLA/escalation engines, notification retry queue, and append-only audit logging.
- **Automated Unit/API Tests:** 27 tests passing (`.\.venv\Scripts\pytest.exe -v`) across `tests/test_{auth,grievance,routing,sla,verification,audit,e2e_workflows}.py`.

### Implemented But Not Yet Verified Against Live PostgreSQL
- **Alembic Migrations (`database/alembic/versions/`):**
  - `0001_baseline` (verified baseline matching `database/docs/live_schema_baseline.sql`)
  - `0002_workflow_security_fixes`
  - `0003_hierarchy_concurrency_hardening`
  - `0004_evidence_audit_hardening`
  - `0005_sla_management`
  - `0006_notifications`
  - *Status:* Verified offline via `alembic upgrade head --sql`. Not yet executed against `incursion_test` or `incursion_dev`.
- **Synthetic Amravati Seeds:** `database/seeds/amravati_synthetic.py` (idempotent; requires `INCURSION_DEV_SEED_PASSWORD` env var).
- **Live DB Integration Test:** `tests/test_db_integration.py` (currently skipped until `TEST_DATABASE_URL` points to `incursion_test`).

### Partially Implemented
- **Frontend Integration (`Frontend/`):**
  - `Frontend/assets/api.js` is implemented and wired into 5 mobile HTML pages (`login_registration (2).html`, `new_service_request_form.html`, `service_request_status_tracker.html`, `grievance_management (1).html`, `system_sla_settings.html`).
  - 21 remaining HTML pages (all 13 desktop variants + 8 mobile screens) are still static/mock HTML. See `Frontend/docs/FRONTEND_INTEGRATION_AUDIT.md`.

### Missing Functionality
- `Frontend/citizen/citizen_notifications.html` (referenced by citizen bottom navigation).
- Evidence malware/AI scan status endpoint (`PATCH /api/v1/grievances/evidence/{evidence_id}/scan`) for `officer/ai_data_verification (1).html`.
- Shared `Frontend/assets/portal.js` (auth guard, 401 redirect, logout, and Stitch relative-link normalizer).
- Full live-DB E2E workflow tests covering triggers (`0002`–`0004`) in PostgreSQL.

---

## 2. Known Bugs & Architectural Risks

1. **Pre-`0002` Trigger Defects on Existing `incursion_dev`:** Until `0002`–`0004` are applied to `incursion_dev`, the live DB still has the `001`–`010` trigger gaps documented in `database/docs/DATABASE_RECONCILIATION_AUDIT.md` (resolution insert not transitioning status, direct `CLOSED` bypass, unverified `app.actor_*` GUCs, concurrent reporting-line cycle race, mutable `audit_logs`).
2. **Broken Legacy Nav Links in `Frontend/*.html`:** Stitch-exported HTML files link to non-existent paths (e.g., `../citizen-home-dashboard/CitizenHomeDashboard.html`).
3. **Mock Checkboxes on `role_permissions*.html`:** Must be converted to read-only display reflecting server-enforced RBAC.

---

## 3. Frontend Integration Roadmap (Phases F1–F5)

Full details in `Frontend/docs/FRONTEND_INTEGRATION_AUDIT.md`:
- **F1:** Create `Frontend/assets/portal.js` (auth guard, logout, 401 redirect, nav link normalizer) + add `PATCH /api/v1/grievances/evidence/{evidence_id}/scan`.
- **F2:** Wire Auth & Citizen screens (mobile + desktop) and add `citizen_notifications.html`.
- **F3:** Wire Officer screens (`grievance_management*.html`, `ai_data_verification*.html`).
- **F4:** Wire Admin screens (`admin_dashboard*.html`, `audit_logs*.html`, `blockchain_ledger*.html`, `reports_analytics*.html`, `system_sla_settings*.html`, `role_permissions*.html`).
- **F5:** Expand `tests/test_e2e_workflows.py` and run full verification.

---

## 4. Database Verification Requirements (Next Team Action)

1. Create a clean `incursion_test` PostgreSQL 19 database.
2. Run `alembic upgrade head` with `ALEMBIC_DATABASE_URL` pointing to `incursion_test`.
3. Diff `incursion_test` (`0001_baseline`) against `database/docs/live_schema_baseline.sql`.
4. Run `pytest -v` with `TEST_DATABASE_URL` pointing to `incursion_test` (never `incursion_dev`).
5. Take a `pg_dump -Fc` backup of `incursion_dev`, then `alembic stamp 0001_baseline` and `alembic upgrade head` on `incursion_dev`.

---

## 5. How a New Developer Starts Contributing

1. Clone the repository and check out branch `database`.
2. Follow **Windows Development Setup** in `README.md` to create `.venv`, install `requirements.txt`, and create `.env` from `.env.example`.
3. Run `.\.venv\Scripts\pytest.exe -v` to confirm the baseline 27 unit/API tests pass.
4. Pick up **Database Verification** (Section 4) or **Frontend Phase F1** (`Frontend/assets/portal.js`) using `Frontend/docs/FRONTEND_INTEGRATION_AUDIT.md`.
