# INCURSION — FRONTEND INTEGRATION AUDIT & IMPLEMENTATION PLAN

**Date:** 2026-12-31  
**Branch:** `database`  
**Scope:** Complete inventory of all 26 HTML files under `Frontend/`, comparison against `MASTER_IMPLEMENTATION_STATUS.md`, endpoint mapping against `backend/routes/*.py`, and phased integration plan.

---

## 1. Summary & Comparison Against `MASTER_IMPLEMENTATION_STATUS.md`

- **Verified:** `MASTER_IMPLEMENTATION_STATUS.md` accurately lists Stage 14 (Frontend Integration) as `PARTIALLY COMPLETE`.
- **Confirmed Inventory:** `Frontend/` contains **26 HTML files** (13 mobile + 13 desktop variants) and **1 shared JS client** (`Frontend/assets/api.js`).
- **Currently Wired (`api.js` included + `IncursionAPI` called):** **5 of 26** HTML files (all mobile variants):
  1. `Frontend/login_registration (2).html`
  2. `Frontend/citizen/new_service_request_form.html`
  3. `Frontend/citizen/service_request_status_tracker.html`
  4. `Frontend/officer/grievance_management (1).html`
  5. `Frontend/admin/system_sla_settings.html`
- **Not Yet Wired (`api.js` absent):** **21 of 26** HTML files (all 13 desktop variants + 8 mobile pages).
- **Important Caveat:** Even the 5 wired mobile pages retain static fallback HTML/mock text when unauthenticated or when `DATABASE_URL` is not live, and **all 26 pages contain broken Stitch-exported relative navigation links** (e.g., `../citizen-home-dashboard/CitizenHomeDashboard.html`, `../officer-dashboard/OfficerDashboard.html`) that do not resolve under `/portal/`.

---

## 2. Page-by-Page Integration Matrix (All 26 HTML Files)

> **Role Mapping Note:** Backend RBAC implements `CITIZEN`, `OFFICER`, and `ADMIN` (`DEPARTMENT_ADMIN` scoped to one department; `SUPERIOR_ADMIN` platform-wide; no separate `DISTRICT_ADMIN` subtype).

| # | Page Name (`Frontend/...`) | User Role | Required API Endpoints | Current Status | Missing Work | Dependencies |
|---|---|---|---|---|---|---|
| 1 | `login_registration (2).html` | Public (Citizen / Officer / Admin) | `POST /api/v1/auth/citizens/login`, `POST /api/v1/auth/citizens/register`, `POST /api/v1/auth/staff/login`, (`POST /api/v1/auth/officers/register`) | **Partially Integrated** | Remove unused OTP mock panel or clarify; add Officer self-registration fields; fix relative links | Live PostgreSQL DB |
| 2 | `login_registration_desktop (1).html` | Public (Citizen / Officer / Admin) | Same as #1 | **Mock / Unwired** | Wire `assets/api.js`, real login/register handlers, error/loading states | #1 pattern |
| 3 | `citizen/citizen_home_dashboard.html` | Citizen | `GET /api/v1/citizen/me`, `GET /api/v1/citizen/grievances`, `GET /api/v1/notifications` | **Mock / Unwired** | Replace static counts/cards with live grievance stats, recent updates, unread badge, fix nav links | Auth token + Live DB |
| 4 | `citizen/citizen_home_dashboard_desktop.html` | Citizen | Same as #3 | **Mock / Unwired** | Wire `../assets/api.js` + live dashboard hydration + nav links | #3 |
| 5 | `citizen/new_service_request_form.html` | Citizen | `GET /api/v1/grievances/reference/{districts,departments,categories}`, `POST /api/v1/grievances`, `POST /api/v1/grievances/{id}/evidence` | **Partially Integrated** | Wire department-change -> reload categories; remove static fallback options when authenticated; fix nav links | Auth token + Seeded reference data |
| 6 | `citizen/new_service_request_form_desktop.html` | Citizen | Same as #5 | **Mock / Unwired** | Wire `../assets/api.js` + cascading dropdowns + submit/evidence upload | #5 |
| 7 | `citizen/service_request_status_tracker.html` | Citizen | `GET /api/v1/grievances/track/{tracking_number}`, `GET /api/v1/grievances/{id}/history`, `GET /api/v1/grievances/{id}/resolutions`, `POST /api/v1/grievances/resolutions/{id}/respond` | **Partially Integrated** | Support `?tracking=` query param; render evidence list; remove static `#CLT20261234` placeholder when logged in; fix nav links | Auth token + Live DB |
| 8 | `citizen/service_request_status_tracker_desktop.html` | Citizen | Same as #7 | **Mock / Unwired** | Wire `../assets/api.js` + search/timeline/accept/dispute | #7 |
| 9 | `citizen/citizen_profile.html` | Citizen | `GET /api/v1/citizen/me`, `PATCH /api/v1/citizen/me` | **Mock / Unwired** | Wire `../assets/api.js`, load real profile, wire profile name update & logout | Auth token + Live DB |
| 10 | `citizen/citizen_profile_desktop.html` | Citizen | Same as #9 | **Mock / Unwired** | Wire `../assets/api.js` + profile load/update/logout | #9 |
| 11 | `officer/grievance_management (1).html` | Officer | `GET /api/v1/officer/me`, `GET /api/v1/officer/grievances`, `PATCH /api/v1/grievances/{id}/status`, `POST /api/v1/grievances/{id}/resolutions`, `POST /api/v1/grievances/{id}/evidence` | **Partially Integrated** | Add status filter, search, evidence upload/view, inline resolution modal (replace `window.prompt`), fix nav links | Officer JWT + `VERIFIED` profile |
| 12 | `officer/grievance_management_desktop (1).html` | Officer | Same as #11 | **Mock / Unwired** | Wire `../assets/api.js` + live queue + status/resolution/evidence actions | #11 |
| 13 | `officer/ai_data_verification (1).html` | Officer | `GET /api/v1/officer/grievances`, `GET /api/v1/grievances/{id}/evidence`, **Missing:** `PATCH /api/v1/grievances/evidence/{id}/scan` | **Mock / Unwired** | Wire evidence queue; add backend scan-status endpoint or mark AI scoring as deferred | **Backend gap:** evidence scan endpoint |
| 14 | `officer/ai_data_verification_desktop (1).html` | Officer | Same as #13 | **Mock / Unwired** | Wire `../assets/api.js` + evidence verification list | #13 |
| 15 | `admin/admin_dashboard.html` | Dept Admin / Superior Admin | `GET /api/v1/admin/analytics/summary`, `GET /api/v1/admin/grievances`, `GET /api/v1/admin/officers`, `POST /api/v1/admin/officers/{id}/verify`, `POST /api/v1/grievances/{id}/assign`, `GET /api/v1/admin/escalations` | **Mock / Unwired** | Replace static KPIs; add live grievance assignment, officer verification, and escalation panel; fix nav links | Admin JWT + Live DB |
| 16 | `admin/admin_dashboard_desktop.html` | Dept Admin / Superior Admin | Same as #15 | **Mock / Unwired** | Wire `../assets/api.js` + live KPIs, assignment & officer verification | #15 |
| 17 | `admin/audit_logs.html` | Superior Admin | `GET /api/v1/admin/audit-logs` | **Mock / Unwired** | Wire `../assets/api.js` + render real audit log rows + pagination/empty state | Superior Admin JWT |
| 18 | `admin/audit_logs_desktop.html` | Superior Admin | Same as #17 | **Mock / Unwired** | Wire `../assets/api.js` + audit log table | #17 |
| 19 | `admin/blockchain_ledger.html` | Superior Admin | `GET /api/v1/admin/audit-logs` (exposes `prev_hash` / `record_hash`) | **Mock / Unwired** | Wire `../assets/api.js` + render SHA-256 hash-chained `audit_logs` records (clarify PostgreSQL hash chain vs blockchain) | `0004_evidence_audit_hardening` + Superior Admin JWT |
| 20 | `admin/blockchain_ledger_desktop.html` | Superior Admin | Same as #19 | **Mock / Unwired** | Wire `../assets/api.js` + hash-chain ledger view | #19 |
| 21 | `admin/reports_analytics.html` | Dept Admin / Superior Admin | `GET /api/v1/admin/analytics/summary`, `GET /api/v1/admin/grievances`, `GET /api/v1/admin/escalations` | **Mock / Unwired** | Wire `../assets/api.js` + populate status breakdown & SLA breach metrics | Admin JWT |
| 22 | `admin/reports_analytics_desktop.html` | Dept Admin / Superior Admin | Same as #21 | **Mock / Unwired** | Wire `../assets/api.js` + analytics charts/metrics | #21 |
| 23 | `admin/role_permissions.html` | Superior Admin (Read-Only) | None (RBAC is server-enforced in `backend/security/privacy.py`) | **Static / Mock Checkboxes** | Make checkboxes read-only reflecting server-enforced RBAC (`CITIZEN`, `OFFICER`, `DEPARTMENT_ADMIN`, `SUPERIOR_ADMIN`); fix nav links | None (informational) |
| 24 | `admin/role_permissions_desktop.html` | Superior Admin (Read-Only) | Same as #23 | **Static / Mock Checkboxes** | Same as #23 | #23 |
| 25 | `admin/system_sla_settings.html` | Dept Admin / Superior Admin | `GET /api/v1/admin/sla-policies`, `POST /api/v1/admin/sla-policies` | **Partially Integrated** | Load existing active SLA policies on page load; fix nav links | `0005_sla_management` + Admin JWT |
| 26 | `admin/system_sla_settings_desktop.html` | Dept Admin / Superior Admin | Same as #25 | **Mock / Unwired** | Wire `../assets/api.js` + load & save SLA policies | #25 |

---

## 3. Identified Missing Functionality & Gaps

1. **Missing HTML Page:** `Frontend/citizen/citizen_notifications.html` does not exist in `Frontend/` even though Citizen bottom navigation links to Notifications (`GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`).
2. **Broken Navigation Links:** All 26 HTML pages contain legacy relative `href` targets (e.g., `../citizen-home-dashboard/CitizenHomeDashboard.html`) instead of actual `/portal/...` filenames.
3. **Missing Backend Endpoint:** `PATCH /api/v1/grievances/evidence/{evidence_id}/scan` (for `ai_data_verification (1).html` to mark `scan_status` `CLEAN` or `REJECTED`).
4. **Missing Admin UI Controls:** No existing Admin HTML screen currently provides Department creation (`POST /api/v1/admin/departments`), Department Admin provisioning (`POST /api/v1/admin/department-admins`), or Grievance-to-Officer assignment (`POST /api/v1/grievances/{id}/assign`) — these should be integrated cleanly into `admin_dashboard*.html`.
5. **Auth & Live DB Prerequisite:** Real end-to-end browser verification requires `DATABASE_URL` configured in `.env` and migrations `0001`–`0006` applied on a PostgreSQL database.

---

## 4. Shared Frontend Requirements (`Frontend/assets/`)

To avoid duplicating logic across 26 HTML files:
1. **`Frontend/assets/api.js` (already exists):** Single source of truth for `fetch`, JWT `Authorization: Bearer` header, `401` redirect to login, and typed endpoint helpers.
2. **`Frontend/assets/portal.js` (proposed):** Shared DOM helper providing:
   - **Auth Guard & Role-Aware Nav:** Redirects unauthenticated users to `/portal/login_registration%20(2).html` (or desktop equivalent), enforces role match (`CITIZEN` / `OFFICER` / `ADMIN`), and wires Logout buttons via `IncursionAPI.clearSession()`.
   - **Navigation Link Normalizer:** Rewrites legacy Stitch `href` paths to actual `/portal/...` routes dynamically without breaking existing layout.
   - **Shared Loading / Empty / Error Banners:** Consistent accessible feedback (`role="status"` / `role="alert"`).

---

## 5. Proposed Implementation Sequence

1. **Stage F1 — Shared Client & Navigation (`Frontend/assets/api.js`, `Frontend/assets/portal.js`):** Add auth guard, 401 handling, nav link normalizer, and shared UI banners; add `PATCH /api/v1/grievances/evidence/{evidence_id}/scan` endpoint if approved.
2. **Stage F2 — Authentication & Citizen Portal (Mobile + Desktop):** Wire `login_registration*.html`, `citizen_home_dashboard*.html`, `new_service_request_form*.html`, `service_request_status_tracker*.html`, `citizen_profile*.html`, and add `citizen_notifications.html`.
3. **Stage F3 — Officer Portal (Mobile + Desktop):** Wire `grievance_management*.html` and `ai_data_verification*.html` with status updates, evidence upload/review, and resolution submission.
4. **Stage F4 — Admin Portal (Mobile + Desktop):** Wire `admin_dashboard*.html` (KPIs, officer verification, grievance assignment, escalations), `audit_logs*.html`, `blockchain_ledger*.html`, `reports_analytics*.html`, `system_sla_settings*.html`, and read-only `role_permissions*.html`.
5. **Stage F5 — Verification & Tests:** Update `tests/test_e2e_workflows.py` to verify all integrated HTML pages, asset links, and backend contracts via `pytest`.
