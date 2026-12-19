# Architecture

## Style and runtime

INBA Hospital is planned as a modular monolith: one FastAPI application, one PostgreSQL database, and a React/TypeScript web client. The initial development environment is Windows 11 with Python 3.12, PostgreSQL, and Node.js installed directly. Docker is not a development prerequisite.

The application uses SQLAlchemy 2 with the psycopg 3 driver and Alembic for schema evolution. Phase 1 provides validated environment-based database settings, a process-scoped engine with bounded pooling, request-scoped sessions, and a database readiness endpoint. The Phase 1 baseline is intentionally empty; Phase 2A adds authentication/RBAC tables (`users`, `permissions`, `user_permissions`, `sessions`, and `security_events`). Forward revision `0003_patients_billing` defines patient and initial billing tables in shared metadata; read-only Alembic verification reports it as the current development database revision.

## Backend boundaries

The backend separates API routing and validation, application services, persistence access, shared security/configuration, and infrastructure adapters. Hospital domains will be organized as modules under `backend/app/modules/`. Each module owns its routes, service rules, schemas, and persistence mappings. Modules interact through service-level interfaces rather than depending on another module's repository internals.

Database configuration is loaded from environment variables and the repository-root `.env` file through Pydantic Settings. `backend/app/core/database.py` owns the cached SQLAlchemy engine/session factory and closes request sessions; application startup does not create or migrate schema. Alembic is configured in `backend/alembic.ini`, reads the same validated settings, and discovers metadata exported by `backend/app/db/models/`; future model modules must be imported there. `GET /health` remains a database-independent liveness response; `GET /health/db` performs a sanitized connectivity check and returns `503` when database settings or connectivity are unavailable.

Phase 2B authentication is implemented in `backend/app/modules/auth/` with thin FastAPI routes, service-layer authentication/session rules, repository database access, Pydantic schemas, and Argon2id/token primitives in `backend/app/core/security.py`. `POST /api/v1/auth/login` issues a random opaque session token in an HttpOnly cookie and stores only its SHA-256 digest; `GET /api/v1/auth/me` validates the session and returns safe identity fields; `POST /api/v1/auth/logout` revokes the server-side session and clears the cookie. The configured absolute session TTL is enforced.

Phase 2C adds reusable backend dependencies in `backend/app/core/dependencies.py`: `get_current_user` validates the existing cookie session, `require_authenticated_user` enforces identity, `require_admin` restricts administration, and `require_permission(code)` applies STAFF grants. ADMIN is authorized by role; STAFF permission checks query active grants and catalog records on each request, so changes apply immediately and no stale permission cache is trusted. Permission lookup failures fail closed. Restricted audit, staff/permission management, settings, and financial approval permissions are ADMIN-only.

The catalog is source-defined in `backend/app/modules/users/permissions.py` and explicitly initialized with `python -m backend.scripts.seed_permissions`. ADMIN staff/account APIs are under `/api/v1/admin`; they create STAFF accounts only, omit role mutation, replace explicit permission assignments, record security events, and revoke sessions on deactivation. Initial ADMIN provisioning is a separate hidden-prompt command: `python -m backend.scripts.create_admin`. Neither command runs at application startup. Existing Phase 2A tables suffice; no Phase 2C migration is required. No administrator is provisioned automatically.

Patient registration/search and PostgreSQL-backed billing/payment flows are implemented in `backend/app/modules/patients/` and `backend/app/modules/billing/`, with corresponding API-driven frontend screens. Billing uses backend Decimal calculations, PostgreSQL NUMERIC fields, idempotency keys, permission checks, security events, and PDF receipts/invoices. The development database is at `0003_patients_billing`; live PostgreSQL transaction and concurrency testing remains pending. Tax and payment-gateway integration are not implemented, and refunds require explicit confirmation that an external refund was processed. Login, session restoration, staff administration, and dashboard summary data are integrated into the frontend. Remaining work includes OPD, IPD, pharmacy, laboratory, broader reporting, login throttling, password recovery, production CSRF/origin policy, frontend behavior tests, and production hardening.

## Frontend boundaries

The React application organizes screens and client-side workflows by feature. Shared components, API services, types, and application setup remain separate from feature code. Login uses the server-managed HttpOnly session cookie; the frontend does not persist credentials or tokens. Patient, staff, dashboard, and billing screens consume APIs, while authorization and business rules remain enforced by the backend. A same-origin `/api` proxy is configured for Vite development; production requires an equivalent proxy/origin and CSRF policy.

## Core design commitments

- Use `Asia/Kolkata` as the hospital timezone and handle timestamps consistently.
- Use UUID primary keys, foreign-key constraints, indexes, and decimal monetary fields in the schema. `0003_patients_billing` uses a fiscal-year sequence table with a natural `period_key` primary key.
- Preserve invoice line descriptions and prices as historical snapshots.
- Treat finalized invoices as immutable; use auditable cancellation, refund, and correction workflows.
- Track inventory through batch-level stock movements and issue by FEFO.
- Keep WhatsApp notifications OFF by default. Enabling them requires complete API configuration. Future delivery uses a transactional outbox and cannot block bill creation.
- Authorization roles are exactly `ADMIN` and `STAFF`; job titles are not roles. ADMIN-only functions and configurable STAFF permissions are enforced by reusable backend dependencies. Every new protected endpoint must use `require_admin` or `require_permission`; frontend checks are only presentation.
- The permission catalog is explicitly initialized and idempotent. Do not initialize it or create an ADMIN during API startup. ADMIN accounts are provisioned only through the controlled operator CLI, which refuses a second active ADMIN.
- Use Argon2id for password hashes. Session bearer tokens are opaque, delivered only in HttpOnly cookies, and stored server-side only as SHA-256 digests. Never log credentials, cookies, or token values.
- Use a configurable absolute session lifetime; logout and staff deactivation revoke sessions. Idle expiry, login throttling, password recovery, and production CSRF/origin/CORS policy remain planned hardening work. Do not treat the current cookie-authenticated mutation routes as production-ready until CSRF/origin controls are implemented and reviewed.
- Encrypt backups before cloud transfer and document restoration procedures.
- Keep database credentials in the ignored local `.env` or an approved production secret store. Never log connection URLs or expose database exceptions through API responses.
- Use Alembic for every schema change; the application must not create/upgrade schema automatically during startup.

## Authorization roles

The only authorization roles are `ADMIN` and `STAFF`. `ADMIN` has full system access and manages staff and permissions; `STAFF` receives explicitly configured permissions that must be checked by backend APIs. Do not create specialist roles for job titles such as Doctor, Nurse, Receptionist, Pharmacist, Lab Technician, or Accountant.

## Billing configuration

`INB/YYYY-YY/000001` is a provisional invoice number format. The implementation must keep numbering configurable and enforce uniqueness. The hospital accountant must approve the final numbering policy before production use.

## Deployment direction

The production target is a local hospital server. Application settings, service startup, database connection details, backup encryption, and cloud destination will be supplied through deployment configuration, not source control. See `docs/deployment.md` and `docs/backup-and-restore.md` as those plans are refined.
