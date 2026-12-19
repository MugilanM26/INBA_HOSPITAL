# INBA Hospital Implementation Status

**Status snapshot:** 2026-11-07  
**Overall maturity:** Early usable application foundation. Authentication/RBAC, login and staff-management UI, patient registration/search, and PostgreSQL-backed billing/payment workflows are implemented. Alembic reports `0003_patients_billing` as the current development database revision. OPD/IPD workflows, broader hospital modules, production hardening, and production readiness remain incomplete.

## Summary by area

| Area | Status | Evidence / boundary |
|---|---|---|
| Backend application | Implemented foundation | FastAPI app in `backend/app/main.py`; database-independent `GET /health` and sanitized `GET /health/db`; health coverage in `tests/backend/test_health.py`. |
| PostgreSQL / SQLAlchemy / Alembic | Foundation and patient/billing schema implemented | Read-only `.venv312` Alembic check reports `0003_patients_billing (head)` as the current revision. No migration was run during this task. |
| Authentication / RBAC | Backend and initial frontend implemented; hardening pending | Argon2id cookie sessions, live backend permission checks, ADMIN staff/permission APIs and initial-ADMIN CLI are implemented. The operator confirmed initial ADMIN provisioning and verified safe login identity output. Login, session restoration and logout are integrated in the frontend. Login throttling, production CSRF/origin policy, password reset and production hardening remain pending. Only `ADMIN` and `STAFF` roles exist. |
| Dashboard | API-backed summary and initial trends implemented; broader reporting pending | Patient/invoice count cards use backend APIs. Permission-protected endpoints provide daily finalized invoice totals and collections for the last 7 India-calendar days, plus patient registrations by week for the last 8 weeks. Broader reporting and other operational analytics remain future work. |
| Patients / OPD | Patient registration and search implemented; OPD pending | Patient records have backend persistence, validation, duplicate safeguards, permission-protected APIs, and frontend registration/search. No OPD encounter or clinical workflow is implemented. |
| IPD / beds | Not implemented | Placeholder navigation/folder only; no admissions, wards, beds, allocation or discharge. |
| Billing | PostgreSQL-backed initial workflows implemented; operational gates remain | Draft/finalized invoices, registered-patient selection, payment collection, receipts, and controlled cancellation/refund/credit-note operations use backend persistence, Decimal/Numeric values, permissions and audit events. The frontend uses these APIs and supports invoice/receipt PDFs. Revision `0003_patients_billing` is the current development database revision. Live PostgreSQL transaction/PDF verification remains incomplete. Tax and payment-gateway integration are not implemented; refunds require confirmation that an external refund was processed. |
| Pharmacy / laboratory | Not implemented | Placeholder navigation/folders only; no inventory, dispensing, tests or results. |
| Reports / audit | Partially implemented (security events only) | Auth success/failure/logout and account/permission administration events are stored in `security_events`; general audit coverage, report APIs, audit readers/access controls, and retention policy are not implemented. |
| Backups | Not implemented | `docs/backup-and-restore.md` is a plan; no backup job, encryption/upload, alerting or tested restoration. |
| Production deployment/security | Not implemented | `docs/deployment.md` describes direction only; no HTTPS, server service, monitoring, production secret management or LAN/firewall configuration. |

## Existing implementation to preserve

- Keep the exact existing health response and health test contract while adding database readiness separately.
- Preserve the app shell, navigation, responsive styles, logo, and module placeholders while extending the API-backed dashboard and operational screens.
- Keep any remaining sample/demo screens isolated; patient and financial workflows must use API-backed records and must not mix in demo identifiers or fabricated data.
- Preserve `.env.example` as placeholder-only and `.gitignore` protections for local environment files, secret keys, logs and backups.
- Existing architecture, development, deployment, backup/restore, and Billing QA documents should be updated in place only for directly related verified changes.

## Repository findings

- Phase 1 and Phase 2A-2C provide the database, authentication and authorization foundations. Patient and billing models/modules are registered in shared metadata; read-only Alembic verification reports `0003_patients_billing` as applied/current. Frontend auth, dashboard, staff, patient, and billing screens use the API.
- Backend runtime dependencies are declared and pinned in `backend/requirements.txt`; the manifest matches versions installed in `.venv312`. No separate fully resolved transitive lock file has been generated.
- Frontend has React, TypeScript, Vite, React Router and jsPDF dependencies, a credentialed API client, cookie-backed auth/session state, protected routing, and staff, patient, dashboard, and billing screens.
- Backend tests use `unittest` with isolated SQLite/mocks where possible. They cover the existing foundation and the patient/billing APIs, but do not independently verify live PostgreSQL migration or concurrency behavior. Frontend build/type-check passes; dedicated frontend behavioral tests are not configured.
- `.env.example` contains placeholders. The backend loads the ignored root `.env` through Pydantic Settings; the project owner reports configuring the database URL and applying revisions through `0002_auth_rbac_foundation`. The first ADMIN was subsequently created through the interactive CLI; no credentials are recorded here.
- `.gitignore` ignores `.env`, local secrets, virtual environments, node modules, logs and backup artifacts.
- Deployment and backup documents clearly indicate plans; Windows server, network, TLS, cloud storage, service manager, retention, RPO/RTO and restore operations remain to be decided/configured.
- The latest Billing QA found a tablet-width header overflow and it was fixed in `frontend/src/styles/index.css`; 1920, 1366, 768 and 390 px viewport checks passed. Browser-native download/print-preview limitations remain documented in the Billing QA report.

## Phase tracking

| Phase | Status | Completion gate |
|---|---|---|
| 1. PostgreSQL integration | Implemented; current schema verified | Read-only Alembic checks report `0003_patients_billing` as the current development database revision. The original `0001_phase1_baseline` is empty. |
| 2A. Authentication/RBAC database foundation | Implemented; application reported by owner | Added typed SQLAlchemy models for `users`, `permissions`, `user_permissions`, `sessions`, and `security_events`; enforced ADMIN/STAFF role constraint, unique identifiers/grants, FKs, timestamps and indexes. Revision `0002_auth_rbac_foundation` follows `0001_phase1_baseline`; the project owner reports it is applied. |
| 2B. Backend authentication | Implemented; included in 61-test backend suite | Argon2id hash/verify; generic login errors; opaque cookie session tokens with only SHA-256 digests stored; configured expiry, active/revoked/expired checks, last-activity updates, logout revocation, sanitized errors and secret-free auth events. APIs: `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/logout`. Operator-reported login was verified. |
| 2C. Backend RBAC and staff administration | Implemented | Default-deny authorization, ADMIN staff/permission APIs, explicit permission catalog and controlled ADMIN provisioning are implemented; the initial ADMIN was provisioned manually by the operator. |
| 3A. Login, dashboard and staff UI | Initial workflows implemented | Cookie-backed login/session flow, API-backed counts and permission-protected dashboard trends, and ADMIN staff/permission screens are implemented; production CSRF/origin, throttling and frontend behavioral tests remain. |
| 3B. Patient registration/search | Implemented; live PostgreSQL workflow testing pending | Patient APIs and UI support registration/search with authorization, validation and duplicate safeguards. Alembic reports `0003_patients_billing` as current. OPD encounters are not included. |
| 4A. Billing/payments initial workflows | Implemented; integration and policy gates pending | Backend invoices, payments, receipts and controlled financial correction flows plus API-backed UI are implemented and covered by isolated backend tests. Alembic reports `0003_patients_billing` as current. Tax, gateway processing, production finance-policy approval and PostgreSQL transaction/concurrency testing remain. |
| OPD/IPD and other clinical/operational modules | Not implemented | Encounters, admissions, beds, pharmacy, laboratory and broader workflows remain future work. |
| 5. Reports/audit/backups | Not started | Reports reconcile; audit is restricted/append-only; encrypted backup restoration is rehearsed and recorded. |
| 6. Security/production deployment | Not started | Production configuration, HTTPS/LAN restrictions, service/monitoring, restore and release checks pass with owner sign-off. |

## Architectural gaps and risks

1. **Phase 1 evidence is owner-reported:** the owner confirms the database migration and current Alembic revision. This status records that terminal output; it is not an independent database/catalog audit. Keep credentials private and re-run health/migration checks after database or environment changes.
2. **Clinical workflows remain incomplete:** patient registration/search is implemented, but OPD encounters are not. IPD/admissions and any encounter-linked billing depend on those future workflows.
3. **Live workflow testing is pending:** although `0003_patients_billing` is the verified development database revision, actual invoice/payment operations have not been independently exercised against PostgreSQL in this task.
4. **Operational scope is partial:** patient registration and initial billing exist, but OPD/IPD, pharmacy, laboratory and broader hospital workflows do not.
5. **Phase 2 hardening remains:** login throttling, password reset, production CSRF/origin/CORS policy and PostgreSQL integration testing require implementation/approval. The first ADMIN was created through the explicit operator CLI; future provisioning/recovery remains a controlled operator action.
7. **Production environment is unresolved:** Windows server version, TLS/reverse proxy, network topology, firewall, service manager, cloud backup provider, alerting, data residency and recovery targets require owners/decisions.
8. **Financial policy is unresolved:** the invoice format in `docs/architecture.md` is provisional and requires approval by the designated finance policy owner; tax, rounding, discounts, refund/cancellation, and receipt policies must be decided before Phase 4.

## Recommended next task

Use a separate, approved test database for end-to-end PostgreSQL patient and billing tests; avoid creating persistent test financial records in the shared development database. Before production or real hospital use, complete CSRF/origin controls, login throttling, policy approvals, and end-to-end operational/security testing. OPD/IPD, pharmacy, laboratory, and other remaining modules are not implemented.

This status page does not mark any phase complete based solely on documentation, directory placeholders, or installed local packages.
