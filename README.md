# Incursion — Close-the-Loop Grievance Management Platform

Incursion is a modular public-grievance management platform designed to track citizen complaints from submission through department/category routing, officer investigation, evidence collection, resolution submission, and citizen acceptance or dispute.

## Objectives

- Separate **Citizen**, **Officer**, and **Admin** (`DEPARTMENT_ADMIN`, `SUPERIOR_ADMIN`) identities and permissions.
- Enforce a strict grievance lifecycle (`SUBMITTED` → `UNDER_REVIEW` → `IN_PROGRESS` → `RESOLUTION_SUBMITTED` → `CLOSED` / `DISPUTED` / `REJECTED`) at both the API and PostgreSQL trigger layers.
- Support multi-district expansion (initial synthetic development data scoped to Amravati district, Maharashtra), SLA tracking/escalation, notifications, isolated evidence storage, and append-only hash-chained audit logs.

## Technology Stack

- **Backend:** Python 3.14, FastAPI, Uvicorn, SQLAlchemy 2.x, Pydantic v2, Pydantic Settings, PyJWT, Argon2id (`argon2-cffi`)
- **Database & Migrations:** PostgreSQL 19, Psycopg 3, Alembic
- **Frontend:** Static Tailwind CSS + HTML prototypes (`Frontend/`) with shared `Frontend/assets/api.js` client served via FastAPI `/portal`
- **Testing:** Pytest, HTTPX (`fastapi.testclient.TestClient`)

## Architecture Overview

- **API Layer (`backend/routes/`, `backend/main.py`):** 33 OpenAPI routes under `/api/v1/*`, `/health`, and `/portal` (static frontend).
- **Security & Auth (`backend/security/privacy.py`):** Argon2id password hashing, JWT Bearer tokens, server-enforced RBAC, and transaction-local PostgreSQL actor context (`set_config('app.actor_*', ..., true)`).
- **Domain Services (`backend/`):** Grievance registration & state-machine workflow, department/category routing, local filesystem evidence storage with SHA-256 checksums, SLA deadline/escalation engine, notification inbox/retry queue, and append-only audit logging.
- **Database Layer (`database/`):** 23 SQLAlchemy 2.x ORM models (`database/orm/`), Alembic migrations (`0001_baseline`–`0006_notifications`), and preserved historical SQL migrations (`database/migrations/001`–`010`).

## Repository Directory Structure

```text
close-the-loop-grievance/
├── .env.example                 # Environment variable template (no real secrets)
├── .gitignore                   # Ignores .env, .venv/, caches, uploads, backups
├── alembic.ini                  # Alembic configuration
├── pytest.ini                   # Pytest pythonpath & testpaths configuration
├── requirements.txt             # Python 3.14 compatible dependencies
├── backend/                     # FastAPI app, routes, domain engines, security
├── config/                      # Pydantic Settings configuration
├── database/
│   ├── alembic/                 # Active Alembic environment & revisions 0001-0006
│   ├── docs/                    # Audits, architecture blueprint, schema baseline
│   ├── migrations/              # Historical SQL 001-010 (READ-ONLY ARCHIVE)
│   ├── orm/                     # SQLAlchemy 2.x domain models (23 tables)
│   └── seeds/                   # Idempotent synthetic Amravati seed script
├── docs/
│   └── DEVELOPER_HANDOFF.md     # External team handoff guide
├── Frontend/                    # Tailwind HTML screens, docs/, and assets/api.js
└── tests/                       # Pytest unit, API, security, and DB tests
```

## Windows Development Setup

### 1. Python Virtual Environment & Dependencies

```powershell
# Create virtual environment with Python 3.14
C:\Users\adity\AppData\Local\Programs\Python\Python314\python.exe -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies inside .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Environment Configuration

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally (never commit `.env`) and set:
- `DATABASE_URL` (e.g., `postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_dev`)
- `TEST_DATABASE_URL` (optional dedicated `incursion_test` database for integration tests)
- `JWT_SECRET_KEY` (strong random 32+ character secret)

## PostgreSQL & Database Migration Instructions

> [!WARNING]
> **Existing Databases (`incursion_dev`):**
> `database/migrations/001`–`010` are **non-idempotent historical SQL files**. **Do NOT re-run `001`–`010` against `incursion_dev`**, and **do NOT drop or reset `incursion_dev`**. Always back up `incursion_dev` (`pg_dump -Fc`) before applying Alembic revisions.

### Fresh / Test Database (`incursion_test`)

```powershell
$env:ALEMBIC_DATABASE_URL="postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_test"
.\.venv\Scripts\alembic.exe upgrade head
```

### Adopting an Existing Database (`incursion_dev`)

1. Verify `incursion_dev` schema matches `database/docs/live_schema_baseline.sql`.
2. Stamp the baseline without re-running `001`–`010`, then upgrade `0002`–`0006`:

```powershell
$env:ALEMBIC_DATABASE_URL="postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_dev"
.\.venv\Scripts\alembic.exe stamp 0001_baseline
.\.venv\Scripts\alembic.exe upgrade head
```

See [database/README.md](database/README.md) for synthetic Amravati seed instructions.

## Running the Backend & Frontend

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload
```

- **API Docs (Swagger UI):** `http://127.0.0.1:8000/api/docs`
- **Health Check:** `http://127.0.0.1:8000/health`
- **Frontend Login Portal:** `http://127.0.0.1:8000/portal/login_registration%20(2).html`

## Running Tests

```powershell
# Unit, API contract, security, and frontend-serving tests
.\.venv\Scripts\pytest.exe -v

# Include live PostgreSQL integration tests (against incursion_test ONLY)
$env:TEST_DATABASE_URL="postgresql+psycopg://postgres:<PASSWORD>@127.0.0.1:5432/incursion_test"
.\.venv\Scripts\pytest.exe -v
```

## Known Limitations

- Alembic revisions `0001`–`0006` and `database/seeds/amravati_synthetic.py` have been verified offline (`alembic upgrade head --sql`), **not yet executed against a live PostgreSQL instance** (`incursion_test` / `incursion_dev`).
- Only 5 of 26 Frontend HTML pages are wired to `Frontend/assets/api.js` (21 pages, including desktop variants, still use static HTML/mock data; see `Frontend/docs/FRONTEND_INTEGRATION_AUDIT.md`).
- Legacy Stitch navigation links inside `Frontend/*.html` still need normalization to `/portal/...`.
- Live PostgreSQL integration test (`tests/test_db_integration.py`) skips automatically until `TEST_DATABASE_URL` is configured.
