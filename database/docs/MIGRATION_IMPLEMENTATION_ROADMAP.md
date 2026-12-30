# INCURSION — MIGRATION IMPLEMENTATION ROADMAP

**Status:** Planning & Design Blueprint (No migrations or commands executed)  
**Repository:** `close-the-loop-grievance` (Branch: `database`, HEAD: `c7e9eeb`)  
**Target Database:** PostgreSQL 19 (`incursion_dev`)  
**Evidence Labels:** `CONFIRMED` | `INFERRED` | `RECOMMENDED` | `UNVERIFIED` | `REQUIRES USER DECISION`

---

## 1. Strategy Comparison

| Criterion | Strategy A: Repair `001`–`010` SQL | Strategy B: Verified Alembic Baseline (`RECOMMENDED`) | Strategy C: Rebuild `incursion_dev` |
|---|---|---|---|
| **Data Safety** | Medium (re-running non-idempotent SQL risks failures/drift) | **High** (preserves `incursion_dev` intact) | Low (destructive; requires verified backup) |
| **Complexity** | High (manual partial-state reconciliation) | **Medium** (verify `live_schema_baseline.sql`, stamp baseline, add corrective revisions) | Low short-term, High if data exists |
| **Migration Reliability** | Low (no tracking table; `003` history gap) | **High** (`alembic_version` tracks every revision deterministically) | High for fresh DB only |
| **Maintenance** | Poor (teammates face ambiguous `001`–`010` history) | **Excellent** (single source of truth in SQLAlchemy + Alembic) | Good |
| **Production Readiness** | Low | **High** | High |
| **Risk of Breaking App** | Medium | **Low** | High if existing state is lost |

**Recommendation (`RECOMMENDED`):** **Strategy B — Verified Alembic Baseline.**  
**Justification:** `live_schema_baseline.sql` (`CONFIRMED`) proves `incursion_dev` already contains all 17 tables, 17 functions, and 24 triggers from `001`–`010`, with zero migration tracking. Strategy B preserves `incursion_dev`, eliminates re-execution errors on `003`–`010`, and establishes Alembic for all future corrective and feature migrations.

---

## 2. Preservation & Baseline Architecture

### 2.1 Preserving Existing SQL Migrations (`001`–`010`)
- `RECOMMENDED`: Do **not** delete or rewrite `database/migrations/001_*.sql` through `010_*.sql`.
- Move or document them as `database/migrations/legacy_sql_001_010/` (or keep in place as a read-only historical archive documented in `database/README.md`) so team history is preserved while Alembic (`database/alembic/`) becomes the sole active migration runner.

### 2.2 Baseline Creation & Pre-Stamp Validation (Do NOT Blindly Autogenerate)
1. **Model Authoring:** Write SQLAlchemy 2.x models in `database/models/` matching `database/docs/live_schema_baseline.sql` 1:1.
2. **Baseline Revision (`0001_baseline`):** Create `0001_baseline.py` manually/reviewed against `live_schema_baseline.sql` (including all PL/pgSQL functions, triggers, partial unique indexes, and identity sequences that `alembic --autogenerate` cannot emit automatically).
3. **Pre-Stamp Validation on `incursion_test`:**
   - Run `alembic upgrade head` on an empty `incursion_test` database.
   - Dump `incursion_test` with `pg_dump --schema-only` and diff against `live_schema_baseline.sql` (excluding `alembic_version`).
   - Run `alembic check` to confirm zero drift between SQLAlchemy models and `incursion_test`.
4. **Adopting `incursion_dev`:**
   - Only after `incursion_test` matches `live_schema_baseline.sql`, run `alembic stamp 0001_baseline` against `incursion_dev` (creates `alembic_version` without re-running `001`–`010` DDL).
5. **Fresh Databases & Teammate Sync:**
   - New environments run `alembic upgrade head` directly from `0001_baseline` through latest revision.
   - Teammates pull Git, activate `.venv`, and run `alembic upgrade head`; CI runs `alembic check` to catch unmigrated model changes.

### 2.3 Rollback & Recovery
- Every Alembic revision (`0002+`) must implement a tested `downgrade()` function.
- Before applying migrations to any shared/staging/prod DB, take a `pg_dump -Fc` snapshot.
- If a migration fails mid-transaction, PostgreSQL DDL transactions roll back atomically.

---

## 3. Corrective & Feature Migration Sequence (Post-Baseline)

| Revision | Purpose | Key Changes |
|---|---|---|
| `0001_baseline` | Verified baseline | Exact 17 tables, 17 functions, 24 triggers from `live_schema_baseline.sql` |
| `0002_workflow_security_fixes` | Fix critical workflow & authz bugs | Auto-transition to `RESOLUTION_SUBMITTED` on resolution insert; block direct `CLOSED`/`DISPUTED` bypass; require active assignment for `IN_PROGRESS`; validate `grievances.district_id = departments.district_id`; add `trg_grievances_updated_at`; fix `010` `VARCHAR(30)` |
| `0003_hierarchy_concurrency_hardening` | Prevent races & drift | Deterministic `FOR UPDATE` locking in `validate_reporting_line()`; `FOR SHARE` in profile/role triggers; guard `account_status`/`department_id` updates; `admin_profiles.is_active` vs `staff_accounts.account_status` check; `staff_reporting_lines` active/date check |
| `0004_evidence_audit_hardening` | Harden evidence & audit | `grievance_evidence` uploader auth trigger + `sha256_checksum` + `retention_until`; append-only triggers on `audit_logs` & `grievance_status_history`; `SYSTEM` actor support; `prev_hash`/`record_hash` on `audit_logs` |
| `0005_sla_management` | Add SLA engine schema | `sla_policies`, `grievance_sla_tracking`, `sla_escalations` + indexes/triggers |
| `0006_notifications` | Add notifications schema | `notifications`, `notification_deliveries`, `notification_preferences` + indexes |

---

## 4. Sequenced Implementation Roadmap (Stages 1–15)

| Stage | Objective | Files Affected | Dependencies | Verification Criteria | Risks & Rollback |
|---|---|---|---|---|---|
| **1. Repo & Env Hygiene** | Add `.gitignore`, `.env.example`, `requirements.txt` | `.gitignore`, `.env.example`, `requirements.txt` | None | `.env` ignored; deps install cleanly in `.venv` | Low; revert files |
| **2. DB Config & Engine** | Implement settings & SQLAlchemy session/pool | `config/config.py`, `database/database.py` | Stage 1 | Connection test passes on `incursion_dev` (read-only) | Low; no DB changes |
| **3. SQLAlchemy Models** | Mirror all 17 live tables in ORM | `database/models/*.py` | Stage 2 | Models import cleanly; metadata matches `live_schema_baseline.sql` | Low; code-only |
| **4. Alembic Baseline** | Initialize Alembic + `0001_baseline` | `alembic.ini`, `database/alembic/` | Stage 3 | `incursion_test` schema diff == `live_schema_baseline.sql`; `stamp` `incursion_dev` | Medium; take `pg_dump` before `stamp` |
| **5. Workflow & Security Fixes** | Apply `0002_workflow_security_fixes` | `database/alembic/versions/0002_*.py` | Stage 4 | Resolution -> `RESOLUTION_SUBMITTED`; direct `CLOSED` rejected | Medium; `alembic downgrade` |
| **6. Hierarchy Hardening** | Apply `0003_hierarchy_concurrency_hardening` | `database/alembic/versions/0003_*.py` | Stage 5 | Concurrent cycle test passes; suspension/transfer guarded | Medium; `alembic downgrade` |
| **7. Evidence & Audit Hardening** | Apply `0004_evidence_audit_hardening` | `database/alembic/versions/0004_*.py` | Stage 6 | `UPDATE`/`DELETE` on `audit_logs` fails; unauthorized upload fails | Medium; `alembic downgrade` |
| **8. SLA Architecture** | Apply `0005_sla_management` + models | `0005_*.py`, `database/models/sla.py` | Stage 7 | Policy, tracking, escalation CRUD & constraints pass | Low; additive tables |
| **9. Notification Architecture** | Apply `0006_notifications` + models | `0006_*.py`, `database/models/notification.py` | Stage 8 | Notification & delivery retry states pass | Low; additive tables |
| **10. Synthetic Amravati Seeds** | Idempotent synthetic dev seed scripts | `database/seeds/amravati_synthetic.py` | Stage 9 | Synthetic Amravati district, depts, categories, 1 Superior Admin seeded | Low; clearly labeled synthetic |
| **11. Automated DB Test Suite** | Implement `pytest` suite on `incursion_test` | `tests/test_*.py`, `tests/conftest.py` | Stage 10 | All 16+ test scenarios pass | Low; isolated `incursion_test` |
| **12. DB Documentation** | Write developer setup & migration guide | `database/README.md` | Stage 11 | New developer can setup, migrate, seed, and test | Low |
| **13. Backend Services & Routes** | Implement `backend/` services + auth contract | `backend/**/*.py` | Stage 11 | API integration tests pass with `SET LOCAL` actor context | Medium; coordinate with auth teammate |
| **14. Frontend Integration** | Wire `Frontend/` HTML forms to FastAPI endpoints | `Frontend/**/*.html` | Stage 13 | End-to-end citizen, officer, admin flows work | Medium |
| **15. Production Readiness** | Least-privilege roles, backup/restore drill, `alembic check` | `database/docs/`, deployment configs | Stage 14 | Security audit & load/concurrency checks pass | Low |

---

## 5. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| `incursion_dev` has undocumented privileges/data | Medium | Medium | Run `pg_dump` backup & interactive `\dp` / row-count check before stamping |
| Autogenerated baseline misses PL/pgSQL triggers/functions | High | Critical | Hand-verify `0001_baseline` against `live_schema_baseline.sql` via `pg_dump` diff on `incursion_test` |
| Auth teammate omits `SET LOCAL app.actor_*` | Medium | High | Enforce via FastAPI DB session dependency + integration tests |
| Deadlocks from concurrent hierarchy/grievance locking | Low | Medium | Lock `officer_profiles` in deterministic UUID order (`ORDER BY officer_id`) |
