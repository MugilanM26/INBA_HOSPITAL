# INBA Hospital — Final Implementation Report

**Review date:** 2026-11-07  
**Project root:** `D:\1.Office\INBA_HOSPITAL`  
**Overall status:** Early usable application foundation; **not production-ready**.

This report summarizes the current source, migration files, project documentation, test suite, and checks actually run. “Complete” describes the initial implementation scope only; it does not imply production readiness or live PostgreSQL workflow verification.

## 1. Project overview and technology

INBA Hospital is structured as a modular monolith with a FastAPI backend and a React/TypeScript frontend. PostgreSQL is the intended database; SQLAlchemy 2 and Alembic provide ORM and schema migration support. The local development setup targets Windows, Python 3.12, and direct installation without Docker.

The backend uses Pydantic Settings, Psycopg 3, Argon2id, and standard-library `unittest`. The frontend uses React, React Router, Vite, TypeScript, Lucide icons, and jsPDF. The configured hospital timezone is `Asia/Kolkata`.

## 2. Five user-facing modules

| Module | Status | Implemented scope and boundary |
|---|---|---|
| Login UI | **COMPLETE** (initial login flow) | Username/password form, password visibility toggle, validation/error feedback, session restoration, protected routing, and logout use the server-managed session cookie. Password reset and production authentication hardening are not implemented. |
| Admin Dashboard | **PARTIALLY COMPLETE** | Shows the signed-in user and API-backed patient/invoice counts, a daily 7-day graph of finalized invoice totals and collected payments, and an 8-week patient-registration graph. Count cards still use patient/invoice list APIs; charts use dedicated permission-protected dashboard endpoints. Clinical activity, broader reporting, and other operational widgets are not implemented. |
| Staff Management | **COMPLETE** (initial administration scope) | ADMIN-facing UI creates STAFF accounts, filters/lists accounts, updates usernames, activates/deactivates accounts, and assigns operational permissions. The backend remains authoritative. Password reset, broader HR/personnel records, and non-ADMIN staff management are not implemented. |
| Patient Registration & Search | **COMPLETE** (initial patient-record scope) | UI and API support patient registration, search/list, read, and update, with generated registration numbers and validation/duplicate safeguards. OPD encounters, clinical records, and patient workflows beyond registration/search are not implemented. |
| REAL Billing & Payments | **PARTIALLY COMPLETE** | Billing is implemented against PostgreSQL-backed patient, invoice, item, payment, refund, and credit-note models; the frontend uses patient and billing APIs, not demo patient data. Draft/finalized invoices, payments, receipts, and financial adjustments are implemented. Live PostgreSQL writes/concurrency and real browser PDF downloads remain **NOT VERIFIED**; finance-policy approval and operational readiness are outstanding. |

## 3. Backend APIs

The application registers health, authentication, administration, patient, and billing routers in `backend/app/main.py`.

- **Health**
  - `GET /health` — database-independent API liveness.
  - `GET /health/db` — database connectivity/readiness check with sanitized failure responses.
- **Authentication**
  - `POST /api/v1/auth/login`
  - `GET /api/v1/auth/me`
  - `POST /api/v1/auth/logout`
- **ADMIN staff and permissions**
  - `POST /api/v1/admin/staff`
  - `GET /api/v1/admin/staff`
  - `GET /api/v1/admin/staff/{user_id}`
  - `PATCH /api/v1/admin/staff/{user_id}`
  - `POST /api/v1/admin/staff/{user_id}/activate`
  - `POST /api/v1/admin/staff/{user_id}/deactivate`
  - `GET /api/v1/admin/permissions`
  - `GET /api/v1/admin/staff/{user_id}/permissions`
  - `PUT /api/v1/admin/staff/{user_id}/permissions`
- **Patients**
  - `POST /api/v1/patients`
  - `GET /api/v1/patients`
  - `GET /api/v1/patients/{patient_id}`
  - `PATCH /api/v1/patients/{patient_id}`
- **Billing**
  - `GET /api/v1/billing/settings`
  - `POST /api/v1/billing/invoices`
  - `GET /api/v1/billing/invoices`
  - `GET /api/v1/billing/patients/{patient_id}/invoices`
  - `GET /api/v1/billing/invoices/{invoice_id}`
  - `PATCH /api/v1/billing/invoices/{invoice_id}` (draft updates)
  - `POST /api/v1/billing/invoices/{invoice_id}/finalize`
  - `POST /api/v1/billing/invoices/{invoice_id}/payments`
  - `GET /api/v1/billing/receipts/{receipt_number}`
  - `POST /api/v1/billing/invoices/{invoice_id}/credit-notes`
  - `POST /api/v1/billing/payments/{payment_id}/refunds`
  - `POST /api/v1/billing/invoices/{invoice_id}/cancel`
- **Dashboard**
  - `GET /api/v1/dashboard/billing-trend` — daily finalized invoice totals and collected payments for the last 7 India-calendar days; requires `BILLING_VIEW`.
  - `GET /api/v1/dashboard/patient-trend` — patient registrations by Monday-starting week for the last 8 weeks; requires `PATIENT_VIEW`.

## 4. Database and Alembic

The repository contains three migration revisions:

1. `0001_phase1_baseline` — empty baseline revision.
2. `0002_auth_rbac_foundation` — authentication, roles, permissions, sessions, and security events.
3. `0003_patients_billing` — patient registration and initial billing schema.

Project documentation and the prior read-only Alembic check record `0003_patients_billing` as the current development database revision/head. **No migration was run while preparing this report.**

Tables defined by the models/migrations include:

- Authentication/RBAC: `users`, `permissions`, `user_permissions`, `sessions`, `security_events`.
- Patients: `patients`.
- Billing: `invoice_sequences`, `invoices`, `invoice_items`, `payments`, `refunds`, `credit_notes`.
- Alembic manages its revision bookkeeping in `alembic_version`.

Amounts use SQL `NUMERIC(12, 2)` for billing records. No schema change or database data change was made for this report.

## 5. Authentication, RBAC, and security

- Exactly two authorization roles are implemented: `ADMIN` and `STAFF`.
- Passwords are hashed with Argon2id. The initial ADMIN is created through an explicit interactive CLI; the command prompts for a hidden password and refuses a second active ADMIN.
- Authentication uses opaque server-side session tokens in an HttpOnly cookie. The database stores SHA-256 token digests, and the server checks session expiry, revocation, and account activity.
- Reusable FastAPI dependencies enforce authentication and authorization on the backend. ADMIN has system access; STAFF access is default-deny and based on explicit permission grants checked on requests. Permission lookup failures fail closed.
- The permission catalog contains 25 codes spanning patients, OPD, IPD, billing/payments, pharmacy, laboratory, reports, audit, staff, permissions, settings, and financial approval. Catalog initialization is an explicit, idempotent CLI action, not API startup behavior.
- Staff endpoints create STAFF only, omit password hashes from responses, revoke sessions when accounts are deactivated, and prevent deactivation of the last active ADMIN. Permission/account operations record security events.
- Authentication and security event data are designed not to record passwords or raw session tokens.

**Remaining security work:** login throttling, password recovery, production CSRF/origin/CORS policy, broader production hardening, and a production security review. Cookie-authenticated mutation APIs should not be exposed to untrusted origins before CSRF/origin controls are implemented and reviewed.

## 6. Invoices, payments, adjustments, and PDFs

### Invoices and payments

- Billing selects persisted registered patients and stores a patient foreign key; nonexistent patient IDs are rejected by the backend.
- Supported invoice item categories are Consultation, Doctor Fee, Laboratory, Pharmacy, and Other Services.
- The backend recalculates invoice totals with Python `Decimal`; client-supplied totals are not the source of truth. Discounts are supported; tax is disabled and no tax rate is invented.
- Draft invoices can be updated; finalized invoices are not editable through draft-update behavior. Fiscal-period invoice numbering uses a sequence table and unique invoice numbers.
- Cash, UPI, and Card are recording methods for money already received; no payment gateway is integrated. Partial and multiple payments are supported. Idempotency keys and transactional invoice locking are implemented to prevent duplicate collection and over-collection.
- Credit notes, invoice cancellation, and refunds are auditable ADMIN-authorized operations. Refund recording requires an explicit confirmation that the external refund has already been processed; the application does not process refunds. Cancellation is restricted when payment/refund/credit records exist.

These controls are present in code and covered by isolated backend tests. They have **not** been proven by live PostgreSQL invoice/payment writes or concurrency tests.

### PDF documents and current download gap

The frontend contains A4 invoice and payment-receipt PDF generation with hospital identity/address, invoice or receipt identifiers, patient details, line items/totals, and paid/balance information. Synthetic invoice and receipt PDF generation was checked for a PDF header, A4 dimensions, expected synthetic patient text, and expected amount text.

**Actual browser-triggered file download is NOT VERIFIED.** Earlier browser testing produced no download event. The current invoice PDF action is shown in the selected persisted invoice detail panel, not as a direct action in each history row; the shared browser currently showed zero saved invoices, so there was no persisted invoice to select and exercise that action. Draft invoices do not have a final invoice number and are not downloadable as finalized invoices. Treat this as a known discoverability/verification gap, not as a confirmed successful download.

## 7. Important implementation files

- Application and shared backend: `backend/app/main.py`, `backend/app/api/health.py`, `backend/app/core/{config,database,dependencies,security}.py`.
- Backend modules: `backend/app/modules/auth/`, `backend/app/modules/users/`, `backend/app/modules/patients/`, `backend/app/modules/billing/`.
- Dashboard trends: `backend/app/modules/dashboard/`; focused coverage is in `tests/backend/test_dashboard.py`.
- Explicit operator commands: `backend/scripts/create_admin.py`, `backend/scripts/seed_permissions.py`.
- Database base and migration discovery: `backend/app/db/base.py`, `backend/app/db/models/__init__.py`.
- Migrations: `backend/alembic/versions/0001_phase1_baseline.py`, `0002_auth_rbac_foundation.py`, `0003_patients_billing.py`.
- Frontend application shell/routing: `frontend/src/app/App.tsx`, `frontend/src/app/navigation.ts`, `frontend/src/app/app.css`.
- Frontend features: `frontend/src/features/auth/`, `dashboard/`, `staff/`, `patients/`, and `billing/`.
- Billing UI/PDF/amount handling: `frontend/src/features/billing/BillingPage.tsx`, `InvoicePreview.tsx`, `billingPdf.ts`, `money.ts`, `types.ts`, and `billing.css`.
- API client: `frontend/src/services/api.ts`.
- Backend tests: `tests/backend/test_health.py`, `test_database.py`, `test_auth_models.py`, `test_auth.py`, `test_users_rbac.py`, and `test_patients_billing.py`.
- Project documentation: `docs/implementation-status.md`, `docs/implementation-roadmap.md`, `docs/architecture.md`, `docs/development-setup.md`, `docs/billing-qa-report.md`, `docs/deployment.md`, and `docs/backup-and-restore.md`.

## 8–9. Tests, TypeScript, and production build

Checks run using the project's `.venv312` interpreter and the installed frontend toolchain:

| Check | Result | Detail |
|---|---|---|
| Backend unittest suite | **PASS — 68 tests, 0 failures** | `.venv312\Scripts\python.exe -m unittest discover -s tests\backend -v`; completed successfully in 2.639 seconds. Tests cover health, database/configuration, authentication, RBAC/staff provisioning, dashboard trends, patients, and billing. |
| Frontend TypeScript | **PASS** | `npm run typecheck`; both `tsc --noEmit` and `tsc --noEmit -p tsconfig.node.json` succeeded. |
| Frontend production build | **PASS** | `npm run build`; TypeScript checks passed and Vite 6.4.5 transformed 1,856 modules and completed the production build. |
| PostgreSQL end-to-end patient/invoice/payment writes | **NOT VERIFIED** | Unit/API tests use isolated SQLite/mocks. No persistent invoice/payment test data was written to the development database. |
| PostgreSQL concurrency behavior | **NOT VERIFIED** | Lock/idempotency logic and PostgreSQL SQL compilation are unit-tested; no live concurrent transactions were exercised. |
| Browser PDF file download | **NOT VERIFIED** | PDF bytes/content generation was checked; an actual browser download event/file was not confirmed. |
| Frontend behavioral test suite | **NOT VERIFIED / NOT CONFIGURED** | `frontend/package.json` defines typecheck/build/dev scripts, but no dedicated frontend test script is configured. |

The current backend command was run as:

```bat
.venv312\Scripts\python.exe -m unittest discover -s tests\backend -v
```

Frontend checks, from `frontend\`:

```bat
npm run typecheck
npm run build
```

## 10–11. Not implemented, not verified, bugs, and remaining work

### Not implemented

- OPD encounters and clinical workflows.
- IPD admissions, wards, bed management, and discharge.
- Pharmacy inventory/dispensing and laboratory orders/results.
- Broader reports, analytics, and general audit-event review/retention tooling.
- Backup jobs, encrypted cloud transfer, and a tested restore drill.
- Production deployment, HTTPS/reverse proxy, monitoring, production secret management, and operational runbooks.
- Payment gateway processing, tax calculation, and actual external refund processing.

### Not verified or pending

- Live PostgreSQL patient registration/search and billing/payment transactions, including concurrent invoice numbering and payment collection.
- Actual browser saving/opening of generated invoice and receipt PDFs.
- Production finance policy approval, including final invoice numbering and tax/discount/refund/rounding policies.
- Production CSRF/origin controls, login throttling, password recovery, and a full security review.
- Frontend automated behavioral tests.

### Documentation mismatch

The current `README.md` still says that hospital workflows and database tables/migrations have not been added, which conflicts with the current source and migration state. `docs/billing-qa-report.md` documents the earlier demo-only billing milestone and must be read as historical evidence, not proof of the current real-billing implementation. The current implementation status and development setup documents describe the later API-backed scope.

## 12. Commands to run the application

Prerequisites: configure the ignored root `.env` with a valid development `DATABASE_URL`; ensure PostgreSQL is running and migration `0003_patients_billing` is already applied. **Do not run a migration just to start the application.**

Start the backend from the repository root:

```bat
cd /d D:\1.Office\INBA_HOSPITAL
.venv312\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Start the frontend in a second terminal:

```bat
cd /d D:\1.Office\INBA_HOSPITAL\frontend
npm run dev
```

Open the frontend at the Vite URL printed in the terminal (normally `http://127.0.0.1:5173`) and the API documentation at `http://127.0.0.1:8000/docs`.

Only when explicitly required for a fresh environment, permission catalog setup and initial ADMIN provisioning are operator actions:

```bat
cd /d D:\1.Office\INBA_HOSPITAL
.venv312\Scripts\python.exe -m backend.scripts.seed_permissions
.venv312\Scripts\python.exe -m backend.scripts.create_admin
```

The ADMIN command prompts for the username and password; do not put credentials in command-line arguments, logs, or this report. The initial ADMIN has already been provisioned according to the project status record.
