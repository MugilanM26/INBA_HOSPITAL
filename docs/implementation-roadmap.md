# INBA Hospital Implementation Roadmap

**Planning snapshot:** 2026-11-07  
**Status:** Phase 1 and Phase 2A are implemented. Backend authentication/RBAC, login and staff-management UI, patient registration/search, and API-backed billing/payment workflows are implemented. Read-only Alembic verification reports `0003_patients_billing` as the current development database revision. OPD/IPD and other operational modules, production hardening, and production readiness remain planned.

## 1. Existing implementation and preservation

The repository is an early modular monolith with FastAPI, PostgreSQL/SQLAlchemy/Alembic, and a React/TypeScript client. Read-only Alembic verification reports `0003_patients_billing` as the current revision. Backend cookie authentication/RBAC and ADMIN APIs are implemented. The frontend has login/session handling, staff/permission management, API-backed dashboard summary with daily billing and weekly patient trends, patient registration/search, and billing/payment screens. Patient and billing modules use the applied schema. OPD/IPD, pharmacy, laboratory, broader reporting, and production operations remain future work.

### Preserve while implementing

- `backend/app/main.py` and `backend/app/api/health.py`: preserve the current `GET /health` response and keep it useful as a liveness check; database readiness must not silently change its contract.
- `tests/backend/test_health.py`: preserve and extend coverage of the health response.
- `frontend/src/app/App.tsx`, `frontend/src/app/navigation.ts`, `frontend/src/components/`, `frontend/src/styles/index.css`: retain existing shell/navigation and responsive behavior while adding protected routes and module screens.
- `frontend/src/features/dashboard/`: dashboard counts and initial trends use permission-protected API data; do not present fabricated patient or financial totals as live data.
- `frontend/src/features/billing/`: use the authorized billing API for real records. Do not mix demo calculations or identifiers with persisted invoices. Preserve the A4 invoice/receipt PDF presentation where appropriate.
- `frontend/public/assets/inba-hospital-logo.jpeg`: retain the supplied logo.
- `.env.example`, `.gitignore`, `README.md`, `docs/architecture.md`, `docs/development-setup.md`, `docs/deployment.md`, and `docs/backup-and-restore.md`: preserve existing content and update only the directly related setup, security, deployment, or operational instructions as phases deliver verified behavior.
- `docs/billing-qa-report.md`: retain as historical test evidence for the earlier demo billing milestone.

### Current scaffold relevant to the plan

- Backend: `backend/app/db/models/__init__.py` registers user/auth, patient and billing models. Revisions `0001_phase1_baseline`, `0002_auth_rbac_foundation`, and `0003_patients_billing` are present; read-only Alembic verification reports `0003_patients_billing` current. Patient and billing APIs use services/repositories and `require_permission`; auth/RBAC/admin APIs are also implemented.
- Frontend: Vite/React/TypeScript with API client, login/session state, protected app shell, staff and permission management, patient registration/search, API-backed dashboard summary and trends, and billing/payment flows. Other module navigation remains future work.
- Tests: backend uses standard-library `unittest`; 68 tests pass for settings, database lifecycle, health, Alembic discovery, auth/RBAC, dashboard trends, patient registration/search, and billing/payment behavior. They use isolated SQLite/mocks and do not verify live PostgreSQL migration or concurrency behavior. Dedicated frontend behavioral and live PostgreSQL integration suites remain future work.
- Configuration: `.env.example` contains placeholders; `.gitignore` excludes local `.env`, secrets, logs, backups, and generated files. `backend/requirements.txt` pins the backend runtime dependencies, including `argon2-cffi` for Argon2id.
- Infrastructure: `infra/` and `backend/app/infrastructure/` contain placeholders only. Existing deployment/backup documents describe plans, not configured services.

## 2. Phase dependencies and release gates

Implementation is intentionally gated; do not begin a later phase until its dependencies and acceptance tests pass.

| Phase | Depends on | Gate before next phase |
|---|---|---|
| 1. PostgreSQL integration | Implemented; migration verified by project owner | The project owner reports successful Alembic upgrade of `inba_hospital_dev`. The original `0001_phase1_baseline` is empty; current schema is reported through Phase 2A head `0002_auth_rbac_foundation`. Preserve the existing settings, engine/session lifecycle, metadata registry and migration history. |
| 2A. Auth/RBAC database foundation | Phase 1 | Models and revision `0002_auth_rbac_foundation` are implemented and covered by backend tests; migration application is reported by the project owner. |
| 2B. Login and authentication | Phase 2A | Authentication endpoints, secure session lifecycle, and security-event tests are implemented. |
| 2C. Backend RBAC and staff administration | Phase 2B | Default-deny permission dependencies, ADMIN-only staff and permission APIs, explicit permission catalog initialization, controlled initial ADMIN provisioning, and authorization/provisioning tests pass. Frontend route guards alone are not acceptance. |
| 3. Patient, OPD foundation, IPD and beds | Phases 1 and 2 | Patient registration/search APIs and UI are implemented; `0003_patients_billing` is current in development. OPD records, admissions, bed transitions, concurrency constraints, and live PostgreSQL workflow tests remain. |
| 4. Real billing and payments | Patient IDs, trusted identity, applied schema, and approved finance policies | Initial backend/frontend invoicing, payments, receipts, and controlled correction flows are implemented. Complete PostgreSQL concurrency/integration testing and finance policy approvals before operational use. |
| 5. Reports, audit and backups | Phases 1–4 (reports depend on delivered operational data) | Report totals reconcile to source records; audit access/integrity tests pass; encrypted backup can be restored in an isolated environment and the restore drill is recorded. |
| 6. Security and production deployment | All previous phases; approved deployment decisions and operational owners | Production checklist, threat/configuration review, HTTPS/LAN access restrictions, monitoring, recovery, and a controlled release/rollback rehearsal pass. |

### Cross-phase dependency not to overlook

Patient registration/search is implemented as a prerequisite and its schema is in migration `0003_patients_billing`, which is current in the development database. OPD encounter/charge linkage is still required before clinical encounter billing; current invoices can only link to registered patients. Do not invent or bill against demo patient data.

## 3. Phase plans

The Phase 2A model/migration, Phase 2B authentication, Phase 2C backend RBAC/account-administration, initial frontend auth/admin screens, patient registration/search, and billing/payment workflows are implemented. Read-only Alembic verification reports revision `0003_patients_billing` current. Other routes/screens below are planning targets, not existing implementations. Keep one versioned API prefix for new business endpoints (`/api/v1`). Preserve `/health` as-is.

### Phase 1 — PostgreSQL database integration (implemented)

**Delivered foundation:** Validated environment-backed settings, cached SQLAlchemy engine/session factory, request session close/rollback lifecycle, shared declarative metadata, Alembic configuration, empty baseline revision, and sanitized `GET /health/db`; existing `GET /health` remains database-independent. The backend runtime manifest is `backend/requirements.txt`, and setup/architecture documentation describes configuration and migrations.

**Database/migration state:** The baseline revision contains no domain-table operations. A read-only Alembic check reports `0003_patients_billing` as the current development database revision. Do not reset the database or rewrite applied revisions. Future schema changes must use new forward Alembic revisions.

**Acceptance evidence:** Phase 1's mocked/unit tests passed at completion. The backend suite contains 61 passing tests, and a read-only Alembic command reports `0003_patients_billing` as current. The isolated backend suite does not establish live PostgreSQL transaction or concurrency behavior. Re-run documented health, migration-status, and test checks after environment or schema changes.

**Preserve:** `backend/app/core/config.py`, `database.py`, `backend/app/db/base.py`, `backend/app/db/models/__init__.py`, `backend/alembic/env.py`, and the baseline migration as the persistence foundation for Phase 2. Continue to keep credentials in ignored local `.env` and never log or expose connection details.

### Phase 2 — User login and role-based access control

**Goal:** Establish backend-enforced identity, sessions, permissions, and administrative user management before exposing real records.

**Phase 2A — database foundation (implemented):** SQLAlchemy models for `users`, `permissions`, `user_permissions`, `sessions`, and `security_events` are registered through the shared metadata. Revision `0002_auth_rbac_foundation` follows the Phase 1 baseline, defines the ADMIN/STAFF constraint, foreign keys, uniqueness constraints, indexes and timezone-aware timestamps, and seeds no users or credentials. Models, constraints, and revision discovery have backend test coverage; the project owner reports that this revision is applied.

**Phase 2B — backend authentication (implemented):** Argon2id password hash/verify, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, and `POST /api/v1/auth/logout` are implemented. Opaque random session tokens are delivered only in an HttpOnly cookie; only their SHA-256 digests are stored. Sessions are checked for expiry, revocation, and active users; logout revokes the session. Generic credential errors and sanitized database failures are returned, and auth events omit credentials/tokens.

**Phase 2C — backend RBAC, staff administration, and provisioning (implemented):** `backend/app/core/dependencies.py` provides current-user, authenticated-user, ADMIN and permission dependencies. ADMIN has full access; STAFF requires explicit, active database grants on each protected endpoint. Restricted audit, staff, permission-management, settings and financial-approval permission codes are ADMIN-only even if a STAFF grant exists. No permission cache is used, so grant/revoke changes apply on the next request. Database/permission lookup errors fail closed with sanitized `503` responses.

The stable catalog is defined in `backend/app/modules/users/permissions.py` and is initialized only through the explicit, idempotent command `python -m backend.scripts.seed_permissions`. It includes `PATIENT_VIEW`, `PATIENT_CREATE`, `PATIENT_UPDATE`, `OPD_VIEW`, `OPD_CREATE`, `OPD_UPDATE`, `IPD_VIEW`, `IPD_CREATE`, `IPD_UPDATE`, `BILLING_VIEW`, `BILLING_CREATE`, `BILLING_UPDATE`, `PAYMENT_COLLECT`, `PHARMACY_VIEW`, `PHARMACY_OPERATE`, `LAB_VIEW`, `LAB_OPERATE`, `REPORTS_VIEW`, `AUDIT_VIEW`, `STAFF_VIEW`, `STAFF_CREATE`, `STAFF_UPDATE`, `PERMISSIONS_MANAGE`, `SETTINGS_MANAGE`, and `FINANCIAL_APPROVAL`. Only `ADMIN` and `STAFF` are roles.

ADMIN APIs under `/api/v1/admin` create STAFF accounts only, list/read/update account records without a role-edit field, activate/deactivate accounts, and list/replace explicit STAFF grants. Account deactivation revokes current sessions in the same transaction. The last active ADMIN cannot be deactivated. Password hashes are Argon2id; API response schemas omit password hashes. Security events record account and permission changes with safe metadata. Existing Phase 2A tables support these operations; no migration is required.

Initial ADMIN provisioning is a manual operator command, never run during application startup: first initialize permissions, then execute `python -m backend.scripts.create_admin`. The CLI reads the username interactively, uses hidden password prompts, hashes with the existing utility, and refuses if an active ADMIN already exists. It does not accept credentials as command-line arguments or seed a default account.

The backend suite currently has 61 passing tests, covering foundation, authentication/RBAC, patient registration/search, and initial billing/payment behavior. Frontend login/staff/patient/billing flows have passed the production TypeScript/Vite build but have no dedicated UI behavior suite. Login throttling, password recovery, production CSRF/origin policy, and live PostgreSQL integration/concurrency tests remain pending. Do not use the system with real hospital data or call it production-ready.

**Fixed role model**

- `ADMIN` is the sole system-administrator role: full system/module/report/audit access, staff-account management, permission assignment/revocation, system settings, and approval of restricted financial operations.
- `STAFF` is the only other role. Staff module access is controlled by individually configurable permissions enforced by the backend. The permission catalog uses stable uppercase codes grouped by module (for example, `PATIENT_VIEW` or `OPD_CREATE`); grants must be explicit, auditable, and revocable.
- Do not create specialist roles such as Doctor, Nurse, Receptionist, Pharmacist, Lab Technician, or Accountant. Operational job titles, if needed, are profile data only and never grant authorization.
- STAFF must never create ADMIN accounts or change any account's role. Role is fixed to `ADMIN` or `STAFF`; there is no role-management API. Provide the initial ADMIN through a controlled operator bootstrap/recovery procedure, not public signup or a staff workflow. ADMIN creates/manages STAFF accounts and grants/revokes their permissions.
- ADMIN has full access by role. STAFF cannot use admin-only settings or restricted audit functions, even if a mistakenly configured staff permission would otherwise appear to grant access; enforce this boundary in backend authorization policy.

**Subtasks**

1. Define the two-role policy and permission catalog: ADMIN full-access capabilities; STAFF permission keys by module/action; restricted financial approvals and admin-only settings/audit boundaries. No specialist authorization roles.
2. **Implemented:** Argon2id password hashing and verification using `argon2-cffi`; password input is bounded and password hashes are not included in API responses. Configurable rehash policy remains future work.
3. **Partially implemented:** login/logout, opaque token creation, expiry checks, revocation, and generic credential errors are in place. Login throttling/lockout, idle expiry, session rotation/revocation on sensitive account changes, and policy decisions remain future work.
4. **Partially implemented:** the session token is delivered in an `HttpOnly`, `SameSite=Lax` cookie; `Secure` is configurable and required in production. Define and implement CSRF/origin controls for production and document reverse-proxy/same-origin assumptions before exposing state-changing cookie-authenticated APIs.
5. **Implemented in Phase 2C:** backend current-user/ADMIN/permission dependencies; default-deny STAFF grants checked live on every request; ADMIN-only restrictions; fail-closed database errors.
6. **Implemented in Phase 2C:** ADMIN staff-account and permission assignment APIs; create STAFF only; no role update field; revoke sessions on deactivation; guard the last active ADMIN; audit account and grant changes.
7. **Implemented in Phase 2C:** explicit idempotent permission initialization and hidden-prompt initial ADMIN provisioning CLI. No bootstrap runs automatically.
8. **Implemented initial workflows:** frontend login/session restoration, protected routing, permission-aware navigation, and ADMIN staff/permission screens. Frontend hiding is presentation only; backend authorization remains authoritative.

**Phase 2B/2C files and modules**

- Implemented: `backend/app/core/security.py` for Argon2id and session-token primitives; `backend/app/core/dependencies.py` for current-user, ADMIN and permission dependencies; auth and users module routes/services/repositories/schemas; `backend/app/main.py` registers routes.
- Planned: `backend/app/api/v1/router.py` for consolidated versioned API aggregation; the current app registers auth/admin routers directly in `backend/app/main.py` without changing `/health`.
- `backend/app/modules/users/{router,schemas,service,repository,models,permissions}.py` for staff accounts, permission catalog/policy, and grants; `backend/scripts/{seed_permissions,create_admin}.py` for explicit operator commands. Keep routes thin, business rules in services, and SQLAlchemy access in repositories.
- `backend/app/db/models/__init__.py` imports auth/user models so the shared `Base.metadata` is visible to Alembic.
- `backend/scripts/create_admin.py` implements one-time initial ADMIN provisioning; no public registration or staff-facing ADMIN creation route.
- No Phase 2C migration is required; existing Phase 2A tables are sufficient. Add a new forward revision only if a later reviewed requirement changes schema.
- Implemented frontend auth/session context, route guards, permission-aware navigation and staff management under `frontend/src/features/`, `frontend/src/services/api.ts`, and `frontend/src/app/`.
- `tests/backend/` covers auth/authorization, staff API, permission catalog/provisioning, dashboard trends, patients, and billing (68 tests currently pass). `tests/integration/` PostgreSQL migration/session tests and dedicated `tests/frontend/` behavior tests remain future work.
- `backend/requirements.txt` includes pinned `argon2-cffi`; no other Phase 2B runtime dependency was added. Frontend `package.json` needs a test script and test-only tooling if none is already available. Update `.env.example`, `docs/architecture.md`, and `docs/development-setup.md` only for implemented behavior.

**Phase 2A database tables**

- `users`: UUID primary key, unique username, password hash, fixed role constrained to `ADMIN` or `STAFF`, active/disabled state, and timezone-aware created/updated timestamps. Decide username case/normalization policy before production use. Never store plaintext or reversible passwords.
- `permissions`: stable unique permission key, module/action description, and active/catalog metadata. Phase 2C definitions are maintained in code and inserted/updated only by the explicit idempotent seed command; do not allow arbitrary new privilege keys from the UI.
- `user_permissions`: explicit STAFF-to-permission grants with foreign keys, uniqueness, timestamps, and granting ADMIN reference. Revocation must be auditable; either retain a grant/revoke history here or record revocation transactionally in `security_events`. ADMIN authority is role-based and does not depend on grants.
- `sessions`: UUID, user foreign key, unique token hash, and timezone-aware created, last-activity, expiry, and nullable revocation timestamps. Apply absolute/idle expiry policy using expiry and last-activity data; never persist raw session tokens.
- `security_events`: append-only authentication and security audit events (success/failure, logout/revocation, account create/update/deactivate, permission grant/revoke, bootstrap/reset), nullable actor/target references, event type, timestamp, and minimal redacted JSON metadata. Deny application-level update/delete and restrict reads to ADMIN.
- Do not add a separate specialist-role table or role-permission join: operational job titles are not authorization roles; staff receive directly assigned permissions.

**Migration history and future changes**

1. Revision `0002_auth_rbac_foundation` creates all five Phase 2A tables in one forward migration after `0001_phase1_baseline`; it inserts no users, permissions, or credentials.
2. Keep revisions forward-only and reviewed; never rewrite or downgrade the applied Phase 1 baseline. Test upgrade from `0001_phase1_baseline` and current-head discovery; migrations are operator-run, never automatic at API startup.
3. Revision `0003_patients_billing` adds patient and initial billing tables after `0002_auth_rbac_foundation`; read-only Alembic verification reports it applied/current in the development database. Do not edit or reapply the migration.
4. If runtime implementation requires schema changes, add later forward revisions rather than editing an applied migration.
5. Provision an ADMIN only through the separate operator workflow using `python -m backend.scripts.create_admin`. Prompt for credentials without echo, hash immediately, do not accept secrets in command-line arguments/logs, and fail if provisioning would replace an existing active administrator. The initial account was manually created by the operator.

**Expected API**

- **Implemented authentication:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/logout`.
- **Implemented ADMIN endpoints:** `POST /api/v1/admin/staff`, `GET /api/v1/admin/staff`, `GET /api/v1/admin/staff/{user_id}`, `PATCH /api/v1/admin/staff/{user_id}`, `POST /api/v1/admin/staff/{user_id}/deactivate`, `POST /api/v1/admin/staff/{user_id}/activate`, `GET /api/v1/admin/permissions`, `GET /api/v1/admin/staff/{user_id}/permissions`, and `PUT /api/v1/admin/staff/{user_id}/permissions`.
- Permission catalog initialization: explicit operator command `python -m backend.scripts.seed_permissions`. Initial ADMIN provisioning: `python -m backend.scripts.create_admin`; there is no public registration or role-change API.
- **Planned:** `GET /api/v1/auth/session` or equivalent session metadata, password reset/change workflow, and any operational domain APIs guarded with `require_permission`.

**Implemented frontend screens**

- Login/session restoration and logout; ADMIN staff list/create/update/activate/deactivate and permission assignment; dashboard is protected by authenticated session. Role is displayed as fixed account type, not an editable control.
- Future module routes must remain protected by authenticated session; backend authorization is authoritative.

**Security and correctness**

- Use `argon2-cffi`'s Argon2id password hasher with versioned parameters and rehash-on-success when policy changes. Use Python `secrets`/cryptographic primitives for high-entropy opaque session tokens; store only a non-reversible token digest and compare safely.
- Generic login errors; throttle login attempts with a documented account/IP strategy that avoids easy denial-of-service against known staff; never reveal whether an account exists or is disabled.
- Issue/rotate session tokens on login and privilege-sensitive changes. Enforce both configurable idle and absolute expiry on every request; logout revokes the current server-side session; ADMIN deactivation/password reset revokes that user's sessions. Define handling for session revocation on password changes.
- Recommended same-origin browser session: `HttpOnly`, `Secure`, `SameSite` cookie; CSRF token/origin checks on state-changing cookie-authenticated requests. Do not put bearer tokens in local storage. Decide production HTTPS and same-origin/reverse-proxy assumptions before enabling secure-cookie behavior.
- Never store plaintext passwords/session bearer tokens; never log password, cookie, authorization header, or reset secret.
- `get_current_user` authenticates a valid, unexpired, unrevoked session and active account. A reusable `require_permission(key)` policy checks every protected API request: ADMIN has full system access; STAFF needs an explicit active grant. Use default-deny and separate explicit ADMIN-only policy for staff management, settings, restricted audit functions and financial approvals. A STAFF grant must never override those boundaries.
- Make permission changes effective on the next authorization check; log grant/revoke with actor, target and permission in the same transaction. Deactivation and credential reset revoke active sessions transactionally.
- The role is immutable through staff APIs: STAFF cannot create ADMIN accounts, modify roles, or grant/revoke permissions. Protect the last usable ADMIN; provision/recover ADMIN only through the controlled operator path.
- Store only minimal, redacted security event metadata; restrict event reads to ADMIN, deny application-level edits/deletes, and define retention/access monitoring. Avoid logging raw login identifiers where not operationally necessary, and never log secrets or session tokens.

**Dependencies**

- Backend: add a pinned, compatible `argon2-cffi` dependency for Argon2id. Existing FastAPI, SQLAlchemy/psycopg, Pydantic Settings and standard-library `secrets`/hashing cover routing, persistence, settings and token generation; no JWT dependency is planned for opaque server-side sessions.
- Frontend runtime: reuse installed React and React Router; no auth-specific runtime package is required for cookie sessions and `fetch(..., { credentials: "include" })`.
- Frontend tests: current `package.json` has no test runner. Select/add a lightweight test-only React/Vite-compatible runner and DOM/user-event utilities (for example Vitest, jsdom and Testing Library) as part of implementation; do not install them during this planning task.
- Keep backend pins and frontend lockfile/package manifest reproducible. Do not add a token/JWT, password-policy, or rate-limit dependency unless an evaluated requirement cannot be met with the existing stack.

**Tests and acceptance**

- **Implemented tests:** Argon2id hash/verify, no plaintext password/token persistence, generic login errors, session lifecycle, safe responses, cookie flags, sanitized failures; unauthenticated/STAFF/ADMIN authorization cases; live grant/revoke behavior; admin-only permission protections; account role immutability; deactivation/session revocation; last-admin guard; idempotent catalog seed; hidden-prompt provisioning/duplicate protection; dashboard trend permissions/aggregation; and patient/billing API behaviors. Full backend suite: 68 tests pass.
- **Remaining backend tests:** CSRF/origin rejection, rate limiting, session rotation/idle expiry, password rehash, and PostgreSQL integration.
- **Implemented API tests:** unauthenticated denied; ADMIN access; STAFF allowed only with an active explicit permission; missing/revoked grant denied; ADMIN-only audit denied even if a stray STAFF grant exists; only ADMIN can manage accounts/grants; attempts to create ADMIN/change roles fail; permission changes are audited and immediately effective; deactivation revokes sessions; last ADMIN cannot be disabled.
- **Remaining PostgreSQL integration tests:** validate catalog/grant constraints and concurrent last-ADMIN/provisioning protection against a disposable PostgreSQL database; no destructive production DB tests.
- Alembic tests: upgrade disposable PostgreSQL from `0001_phase1_baseline` through every Phase 2 revision, verify indexes/constraints/seeds, verify `alembic current`, and ensure no data loss on supported migration path. No production DB destructive tests.
- Frontend tests: login success/failure/expiry, protected route redirects, logout, permission-aware navigation and staff permission UI. Confirm API remains the authorization boundary when routes are called directly.
- Acceptance: all protected backend endpoints default-deny; exact two-role constraint is enforced; sessions expire/revoke as specified; critical audit events are durable and ADMIN-only to read; `/health` remains unchanged; dashboard, navigation, staff, patient, and billing screens remain functional.

**Risks / decisions**

- Approve catalog changes, username normalization policy, ADMIN bootstrap/recovery ownership, password recovery process, idle-session timeout, lockout limits, and production CSRF/origin/CORS policy. The implemented session currently uses a configurable absolute TTL.
- Cookie-based same-origin vs split-origin deployment determines CSRF/CORS strategy; settle before production. `AUTH_COOKIE_SECURE` defaults to enabled; local plain-HTTP development requires opting out, while production settings reject disabling it.

### Phase 3 — Patient, OPD foundation, IPD admission and bed management

**Goal:** Establish linked patient and encounter records, then implement auditable admission, allocation, transfer, and discharge.

**Implemented initial slice:** Patient registration, search, detail, and update APIs plus the patient frontend are available. They depend on revision `0003_patients_billing`, which is not yet applied. OPD visits, admissions, beds, transfers, and discharges remain planned.

**Subtasks**

1. Agree minimum patient identity/demographic fields, duplicate-search rules, correction/merge process, retention, and patient-number format.
2. **Implemented:** patient registration/search/detail/update with validation and duplicate safeguards, guarded by explicit STAFF permissions and enforced on the backend. Apply the pending migration before using with PostgreSQL.
3. Implement minimum OPD encounter/visit capture needed to link consultations/services to a patient and support Phase 4 charges; avoid clinical notes/diagnoses until approved clinical scope and privacy controls exist.
4. Configure wards and beds; track active/inactive/maintenance status.
5. Implement admission number generation, admission, bed allocation/transfer, discharge, history, and controlled correction.
6. Enforce one active bed assignment per bed and no overlapping active assignments per admission using transactions plus database constraints/locking; record all transitions.
7. Add authorized frontend patient, OPD intake, ward/bed, admissions, transfer and discharge screens.

**Expected files/modules**

- `backend/app/modules/patients/`, `opd/`, `ipd/` with routes, schemas, services, repositories and models
- Shared patient identity/numbering/date helpers under `backend/app/shared/` as warranted
- Alembic migrations; `frontend/src/features/patients/`, `opd/`, `ipd/`; shared API client/types
- Backend/integration/frontend tests; update architecture/development docs

**Expected database tables**

- `patients`, optional `patient_contacts` / `patient_identifiers` only if approved
- `opd_visits` (minimal encounter records; add only required fields)
- `wards`, `beds`, `admissions`, `bed_assignments` (history-preserving), `admission_events`
- `admission_sequences` or database sequence/locking strategy for unique admission numbers
- Foreign keys, unique/index constraints, checks, and appropriate restrictive delete policies

**Expected API**

- `GET /api/v1/patients?query=...`, `POST /api/v1/patients`, `GET /api/v1/patients/{patient_id}`, `PATCH /api/v1/patients/{patient_id}`
- `POST /api/v1/opd/visits`, `GET /api/v1/opd/visits`, `GET /api/v1/patients/{patient_id}/opd-visits`
- `GET /api/v1/wards`, `POST /api/v1/wards`, `GET /api/v1/beds`, `POST /api/v1/beds`, authorized ward/bed status updates
- `POST /api/v1/admissions`, `GET /api/v1/admissions`, `GET /api/v1/admissions/{admission_id}`, `GET /api/v1/patients/{patient_id}/admissions`
- `POST /api/v1/admissions/{admission_id}/bed-assignments`, `POST /api/v1/admissions/{admission_id}/transfers`, `POST /api/v1/admissions/{admission_id}/discharge`

**Frontend screens**

- Patient search/register/detail/edit; OPD patient check-in/visit; ward/bed inventory and availability; admission/transfer/discharge; patient admission history.

**Security and correctness**

- Enforce ADMIN/STAFF permissions and least-privilege patient access; audit sensitive patient access/changes; minimize PHI in list responses/logs.
- Use transactional admission/bed allocation and DB constraints, not only preflight UI checks.
- Use explicit timezone-aware timestamps and retain former bed assignments/admission events; avoid hard deletion of referenced records.

**Tests and acceptance**

- Patient validation, authorized CRUD/search, duplicate and concurrent registration tests.
- OPD visit linkage and permission tests.
- Concurrent bed allocation race test; no overlapping assignments; failed transactions roll back; transfer/discharge history and authorization tests.
- UI e2e verifies available beds, patient linkage, admission history, and role denial.

**Risks / decisions**

- Confirm identifier/duplicate policy, patient data minimization, privacy/retention rules, permitted clinical content, bed naming/ward structure, admission-number format, and discharge correction policy.
- The project goal expects OPD throughput, but no OPD phase exists in the six-phase list; scope it explicitly here or approve a separate prerequisite before admission/billing.

### Phase 4 — Real billing, payments, receipts

**Goal:** Extend the implemented patient-linked billing/payment foundation into approved, auditable financial workflows. Revision `0003_patients_billing` is pending application; current billing is patient-linked but not linked to OPD/IPD because those modules are not implemented.

**Implemented initial slice:** Draft/edit/finalize invoices, payment collection, receipts, and controlled cancellation/refund/credit-note operations are API-backed. The frontend creates and searches invoices, records payments, and generates invoice/receipt PDFs. Backend tests pass, but PostgreSQL integration/concurrency tests and finance policy approval remain required before real operations.

**Subtasks**

1. Approve service catalog, invoice lifecycle, tax/GST treatment, rounding, discount authority/limits, receipt format, numbering format, and accounting close/correction policies.
2. **Implemented for registered patients:** draft invoices snapshot item description, category, quantity, unit price, tax/discount and final amounts. OPD/admission linkage remains pending; tax is currently disabled.
3. Use PostgreSQL `NUMERIC` mapped to Python `Decimal`; calculate and validate all money in the backend service layer. Client values are display/input only.
4. Allocate unique invoice numbers in a transaction using a database-backed sequence/counter and approved format. Never reuse finalized numbers.
5. Finalize invoices atomically and make finalized items/totals immutable. Corrections use cancellation/credit note workflows, never edit/delete finalized financial history.
6. Implement multiple/partial payments, idempotency keys, payment mode, amount, reference metadata, receipts, outstanding calculations and authorized refunds.
7. Add permission/amount-authorized discounts, ADMIN approval for restricted financial operations, and append-only financial audit events.
8. **Implemented:** Billing UI uses API-backed drafts, finalization and payment history; demo patient/invoice fixtures have been removed from the billing feature.
9. **Implemented:** invoice and payment receipt PDFs are generated from API records. External payment processing is not integrated.

**Expected files/modules**

- `backend/app/modules/billing/{router,schemas,service,repository,models}.py`, shared currency/numbering utilities
- Migrations under `backend/alembic/versions/`
- `frontend/src/features/billing/` API-driven invoice, payments, receipt/print screens; `frontend/src/services/`
- Integration/concurrency/idempotency/authorization tests; finance workflow documentation

**Implemented database objects and API**

- Migration `0003_patients_billing` defines `invoices`, `invoice_items`, `invoice_sequences`, `payments`, `refunds`, and `credit_notes`, linked to patients and acting users. A separate service catalog, receipts table, or idempotency table is not currently used; idempotency keys and receipt numbers are stored on their corresponding records.
- `GET /api/v1/billing/settings`; `POST`/`GET /api/v1/billing/invoices`; `GET /api/v1/billing/patients/{patient_id}/invoices`; `GET`/`PATCH /api/v1/billing/invoices/{invoice_id}`; `POST /api/v1/billing/invoices/{invoice_id}/finalize`; `POST /api/v1/billing/invoices/{invoice_id}/payments`; `GET /api/v1/billing/receipts/{receipt_number}`.
- Restricted financial actions: `POST /api/v1/billing/invoices/{invoice_id}/credit-notes`, `POST /api/v1/billing/payments/{payment_id}/refunds`, and `POST /api/v1/billing/invoices/{invoice_id}/cancel`.
- PostgreSQL integration/concurrency tests and finance-owner policy approval remain gates before operational use.

**Still planned**

- Decide whether a maintained service catalog and discount-request/approval workflow are required; implement only after policy approval.
- Add OPD/IPD-linked invoice creation, billing reports/outstanding endpoints, external payment integration only if separately approved, and any additional receipt/report APIs.
- Implement patient/OPD/IPD-linked screens as those clinical workflows become available. Current frontend includes patient-linked draft invoices, finalization, payments, history, and invoice/receipt PDFs.

**Security and correctness**

- Backend is sole source of truth for prices, totals, permissions and balances; use `Decimal` and DB `NUMERIC`, never binary floats for money.
- Idempotent payment creation must handle retries/concurrent duplicates safely. Do not store card credentials or process card/UPI payments directly unless a separately approved gateway integration exists.
- Restrict invoice, payment, refund and receipt access by STAFF permissions and patient context; require ADMIN approval for restricted financial operations; avoid PHI/payment secrets in logs.
- Enforce finalized immutability and audit trail at service and database boundaries; use transactions and unique constraints.

**Tests and acceptance**

- **Implemented unit/API coverage:** Decimal monetary fields, invoice/payment lifecycle, idempotency, permissions, financial approval actions, audit events, and safe receipt/invoice response data; included in the 61-test backend suite.
- **Remaining PostgreSQL/integration tests:** concurrent invoice-number allocation/payment, production-database precision and reconciliation, role/approval matrix under concurrent requests, and migration upgrade verification.
- **Remaining policy tests/decisions:** tax, discount limits/approval, rounding, external refund reconciliation, OPD/IPD linkage, and reports are not implemented.

**Risks / decisions**

- The hospital's designated finance policy owner must approve existing provisional `INB/YYYY-YY/000001` numbering before production; this is an approval responsibility, not an authorization role.
- Decide tax/GST, rounding, discounts, deposits, split payments, overpayments, refunds, receipt numbering, cancellation reasons, financial retention, and whether payment gateway integration is in scope. No real payment processing until approved and integrated.

### Phase 5 — Reports, audit logs, backups

**Goal:** Provide reconciled operational reporting, protected audit history, and proven backup/restore operations.

**Subtasks**

1. Define metrics, timezone/date-boundary semantics, filters, permissions, export formats, and reconciliation rules with hospital owners.
2. Implement reports from authorized query/service layer with indexes and pagination/aggregation suitable for small hospital workload.
3. Generalize append-only audit events for important patient, OPD/IPD, bed, invoice, payment, discount, refund, user and security actions.
4. Record actor, action, entity, timestamp, request/correlation ID, and minimal relevant before/after metadata; redact secrets and unnecessary PHI.
5. Restrict audit search/export to ADMIN and prevent STAFF/application database roles from update/delete.
6. Implement PostgreSQL backup job, encryption before offsite transfer, retention, integrity checks, status/failure alerts, and Windows scheduling/service integration.
7. Document and rehearse isolated restore, verification, RPO/RTO, key recovery, and incident escalation.
8. Add reports and audit/backup status screens with ADMIN-only audit/backup controls and STAFF access limited by explicit permissions.

**Expected files/modules**

- `backend/app/modules/reports/`, `backend/app/modules/audit/` or shared audit service, `backend/app/infrastructure/backup/`
- `backend/scripts/` for operator-invoked/automated backups and restore verification
- `infra/backup/`, `infra/windows/` scripts/configuration placeholders; do not commit credentials or encryption keys
- `frontend/src/features/reports/`, audit/backup administration UI as authorized
- Migrations, reports/audit/backup tests; update `docs/backup-and-restore.md`, `docs/deployment.md`

**Expected database tables**

- `audit_events` append-only (or partitioned when justified), `backup_runs`/backup metadata without secrets
- No report snapshot tables unless query performance and reconciliation justify them.

**Expected API**

- `GET /api/v1/reports/opd/daily`
- `GET /api/v1/reports/ipd/admissions-discharge`
- `GET /api/v1/reports/beds/occupancy`
- `GET /api/v1/reports/billing/daily-collections`, `GET /api/v1/reports/billing/outstanding`
- `GET /api/v1/reports/pharmacy/stock`, `GET /api/v1/reports/laboratory`
- `GET /api/v1/audit-events` (strictly authorized, filtered/paginated)
- `GET /api/v1/admin/backups` and optional controlled `POST /api/v1/admin/backups` (prefer scheduler/operator workflow; never expose arbitrary command execution)

**Frontend screens**

- Date-ranged operational/financial reports; restricted audit search/detail; restricted backup history/health and restore-drill status.

**Security and correctness**

- Parameterized, bounded queries; role restrictions; audit metadata minimized/redacted; audit rows immutable to application users.
- Encrypt backups before transfer; separate encryption key from backup storage; restrict PostgreSQL network access.
- Do not report a backup successful until command exit, integrity/size checks, encryption/upload and logs confirm success. Never put secrets in job logs.

**Tests and acceptance**

- Reconcile report totals against source rows over Asia/Kolkata day boundaries and DST-independent timezone handling.
- Verify access restrictions, pagination/filter limits, audit append-only behavior, and secret/PHI redaction.
- Run backup integrity check and perform a restore into isolated PostgreSQL; execute application smoke/integrity tests; record restore duration and result before production.
- Exercise failed backup/upload and alert delivery; confirm retention deletes only authorized expired artifacts.

**Risks / decisions**

- Approve report definitions, data retention/access, backup interval, RPO/RTO, retention, encryption/key custody, cloud provider, alert channel, and restore authority.
- Verify notification infrastructure is not falsely assumed: WhatsApp is disabled in `.env.example`; do not use it as an operational alert channel before approved provider setup.

### Phase 6 — Security hardening and production deployment

**Goal:** Release the verified system on a hospital-local Windows server with controlled LAN access and tested recovery.

**Subtasks**

1. Threat model PHI/financial workflows and review authorization, session/cookie, CSRF, CORS, input validation, error handling, dependencies, and logging.
2. Configure production secrets outside source control, rotation/ownership, separate DB roles for app and migrations, least privilege and restricted PostgreSQL listeners/firewall.
3. Configure HTTPS termination and certificate lifecycle for LAN clients; enforce secure cookies and explicit CORS origins.
4. Build immutable/reproducible frontend/backend release artifacts; define versioned migration, preflight, backup, rollback and health checks.
5. Configure Windows service supervision/restart, restricted service account, log rotation/retention, time synchronization, monitoring and alerting.
6. Validate LAN network segmentation, authorized workstations, firewall rules, administrative access, update/patch ownership and incident response.
7. Complete security review, backup restoration drill, user acceptance, training and controlled go-live approval.
8. Document operations, access provisioning/deprovisioning, incident response, maintenance window, release/rollback, and recovery contacts.

**Expected files/modules**

- `backend/app/core/config.py`, middleware/security/error/logging configuration; API CORS and trusted-host configuration
- `infra/windows/`, `infra/server/`, release scripts/service configuration; deployment checklists
- `frontend/` production API base configuration and secure session behavior; no hardcoded production endpoints/secrets
- Security/configuration/deployment tests and updates to `docs/deployment.md`, `docs/backup-and-restore.md`, README

**Expected database tables**

- No domain schema changes expected. Any operational schema additions must be a reviewed Alembic migration; audit/backup metadata follows Phase 5.

**Expected API**

- No new business API is required. Harden existing versioned APIs and health/readiness endpoints. Readiness must not expose sensitive DB details publicly.

**Frontend screens**

- Production-safe login, role-aware navigation, session expiry, and non-sensitive operational status. Remove/disable demo functions in production builds or ensure strict isolation and labeling.

**Security and correctness**

- HTTPS; strict CORS; restricted DB network; secure secret/key handling; default-deny authorization; input validation; safe sanitized errors; dependency patch process; least privilege.
- Do not expose PostgreSQL directly to public internet. Restrict LAN access to authorized clients and server ports; verify firewall from both allowed and denied networks.
- Avoid logging tokens, passwords, full PHI, or payment secrets; protect log/audit access.

**Tests and acceptance**

- Configuration negative tests (missing/weak secrets, wildcard CORS, debug enabled, insecure cookie/TLS) fail closed.
- Security regression suite for authentication, RBAC, CSRF, CORS, rate limits, injection-safe query use, object-level access, and error leakage.
- Verify service restart/health, migration preflight/rollback, HTTPS and authorized LAN access, denied external DB access, monitoring/alerts, backup recovery.
- Production checklist signed by technical owner and hospital operational/finance owners; no release with unresolved critical/high findings.

**Risks / decisions**

- Confirm Windows Server edition/version, hardware/storage/UPS, TLS certificate authority, LAN topology/VLAN/firewall, hosting/reverse proxy, service manager, patch windows, monitoring/alert provider, cloud provider, privacy/regulatory obligations, and accountable operators.
- Confirm hosting and backup architecture can meet agreed recovery objectives and keep PHI within approved jurisdictions.

## 4. Cross-cutting engineering rules

- Keep business rules in services; use routers for HTTP contract/authentication dependency wiring, schemas for validation, repositories for persistence boundaries, and models for durable constraints.
- Use UUID primary keys and explicit foreign keys/indexes/check constraints; use Alembic for every schema change and review migration downgrade/restore implications.
- Use synthetic fixtures only. Do not copy production patient information into development or tests.
- Use `Asia/Kolkata` for reporting/date boundaries and aware timestamps; document storage convention.
- Keep secrets out of source, logs, reports, generated artifacts and test output.
- Test authorization at backend endpoints and financial/concurrency invariants against PostgreSQL; do not treat UI-only tests as proof of backend controls.
- Keep dashboard and real API-backed Billing behavior available during development; do not introduce demo patients or financial records into live billing.
- Update implementation status and relevant setup/architecture/operations documentation after each gated phase.

## 5. Decisions to resolve before the affected phase

1. Backend dependency manifest and synchronous/asynchronous SQLAlchemy/psycopg approach (Phase 1).
2. Local PostgreSQL installation/version, DB ownership, pool sizing and development database lifecycle (Phase 1).
3. Phase 2 policy details: STAFF permission catalog/default grants, login identifier, idle and absolute session lifetimes, lockout/throttling thresholds, secure cookie/CSRF deployment assumptions, password reset and initial ADMIN recovery ownership. The role model is finalized as exactly `ADMIN` and `STAFF`; these decisions must not introduce specialist roles.
4. Patient identity/duplicate/retention policy, OPD intake scope, admission numbering, ward/bed model and discharge correction (Phase 3).
5. Finance-owner-approved invoice numbering, tax/GST, rounding, discounts/approvals, payment/refund/cancellation/credit-note and receipt policies (Phase 4).
6. Report definitions, audit retention/access, backup RPO/RTO/retention, cloud destination, encryption key custody and alert channel (Phase 5).
7. Production Windows server, TLS/CORS/reverse proxy, LAN segmentation, service manager, monitoring, patch ownership and privacy/regulatory obligations (Phase 6).

## 6. Recommended next implementation task

Backend authentication/RBAC, initial frontend auth/admin screens, patient registration/search, and API-backed billing/payment workflows are implemented. Revision `0003_patients_billing` is the verified current development database revision. Next, run PostgreSQL end-to-end billing tests only against an approved isolated test database. Before production or real hospital use, complete login throttling, CSRF/origin/CORS policy, policy approvals, and end-to-end testing. OPD/IPD, pharmacy, laboratory, and other remaining modules are not implemented. This roadmap records the plan and does not authorize later phases.
