# Incursion Database Architecture & Migration Guide

## Architecture
- **PostgreSQL 19** with **SQLAlchemy 2.x** ORM models (`database/orm/`, re-exported via `database/models.py`) and **Alembic** (`database/alembic/`).
- **23 Tables:**
  - **Identity (3):** `citizen_accounts`, `staff_accounts`, `admin_profiles`
  - **Administration (5):** `districts`, `departments`, `institutions`, `designations`, `grievance_categories`
  - **Hierarchy (3):** `officer_profiles`, `staff_reporting_lines`, `officer_categories`
  - **Grievance Workflow (3):** `grievances`, `grievance_assignments`, `grievance_resolutions`
  - **Evidence & Audit (3):** `grievance_evidence`, `grievance_status_history`, `audit_logs`
  - **SLA Management (3):** `sla_policies`, `grievance_sla_tracking`, `sla_escalations`
  - **Notifications (3):** `notifications`, `notification_deliveries`, `notification_preferences`

## Historical SQL Migrations
`database/migrations/001_initial_schema.sql` through `010_officer_eligibility.sql` are preserved as read-only historical records. **Do not re-run them against `incursion_dev`.**

## Migration Workflow (Alembic)

1. **Validate on a clean `incursion_test` database first:**
   ```powershell
   $env:ALEMBIC_DATABASE_URL="postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_test"
   .\.venv\Scripts\alembic.exe upgrade head
   ```
2. **Adopt an existing `incursion_dev` database (only after verifying schema parity):**
   ```powershell
   $env:ALEMBIC_DATABASE_URL="postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_dev"
   .\.venv\Scripts\alembic.exe stamp 0001_baseline
   .\.venv\Scripts\alembic.exe upgrade head
   ```

## Synthetic Amravati Seed Data
`database/seeds/amravati_synthetic.py` provides idempotent synthetic development data (never real government records). Set `INCURSION_DEV_SEED_PASSWORD` before calling `seed_amravati_synthetic(session)`.

## Running Tests
```powershell
.\.venv\Scripts\pytest.exe -v
```
