# Development setup

## Scope and prerequisites

The development target is Windows 11 with Python 3.12, the existing `.venv312` virtual environment, and PostgreSQL 18 installed locally. Docker is not required. Use the repository root as the working directory for the commands below. The frontend is independent and is not required for backend/database setup.

The Python runtime dependencies, including pinned `argon2-cffi` for Argon2id password hashing, are declared in `backend\requirements.txt`.

## Install backend dependencies

From `D:\1.Office\INBA_HOSPITAL` in Command Prompt:

```bat
.venv312\Scripts\python.exe -m pip install -r backend\requirements.txt
```

The manifest pins compatible FastAPI, Uvicorn, SQLAlchemy 2, Alembic, psycopg 3 binary, Pydantic Settings, Pydantic, and Argon2 dependencies. Do not install packages globally.

## Create the local development database

1. Confirm PostgreSQL 18 is running and accepting connections on the configured local host/port.
2. Connect to the local PostgreSQL administrative database using your approved local administrator account. For example:

   ```bat
   "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d postgres
   ```

3. In the interactive `psql` prompt, create a dedicated application role and database. Set the role password with `\password` so it is prompted interactively and is not stored in shell history or SQL text:

   ```sql
   CREATE ROLE inba_dev LOGIN;
   \password inba_dev
   CREATE DATABASE inba_hospital_dev OWNER inba_dev;
   ```

   If the role or database already exists, inspect it and adjust the setup rather than dropping or recreating it. Never reset or drop an existing database as a setup shortcut.

## Configure environment

From the repository root:

```bat
copy .env.example .env
notepad .env
```

Set `DATABASE_URL` in the local, ignored `.env` file to the dedicated role and `inba_hospital_dev` database. URL-encode special characters in a password. Do not put credentials in `.env.example`, source code, logs, screenshots, issue reports, or committed files. `.gitignore` already excludes `.env`.

The default settings use `APP_ENV=development` and `APP_TIMEZONE=Asia/Kolkata`. `DATABASE_URL` must use the SQLAlchemy driver form `postgresql+psycopg://...` and include a host and database.

## Start the API and check health

```bat
.venv312\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Verify:

- `GET http://127.0.0.1:8000/health` — application liveness only; it does not depend on PostgreSQL.
- `GET http://127.0.0.1:8000/health/db` — database connectivity check. Returns a sanitized `503` if settings are invalid or the database cannot be reached. The response never includes connection details.

Do not expose these development endpoints to an untrusted network.

## Alembic migrations

Run migration commands from the repository root; Alembic reads the same root `.env` settings as the application:

```bat
.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini heads
.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini current
.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

The Phase 1 baseline is empty of domain tables. Phase 2A revision `0002_auth_rbac_foundation` adds authentication/RBAC tables (`users`, `permissions`, `user_permissions`, `sessions`, and `security_events`). Forward-only revision `0003_patients_billing` adds patient and initial billing tables. A read-only `.venv312` Alembic check reports `0003_patients_billing (head)` as the current development database revision. Alembic maintains its own `alembic_version` bookkeeping table. ORM models must extend `backend.app.db.base.Base` and be imported through `backend.app.db.models` so Alembic discovers their metadata. The application does not create or migrate schema automatically at startup.

To check the current revision without changing the database:

```bat
.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini current
```

Revision `0003_patients_billing` was already applied before the current billing work; no migration was run during this task. Do not reapply or alter it. The unit suite uses isolated SQLite/mocks and does not replace end-to-end PostgreSQL transaction testing. Never apply migrations to a production database from a developer shell.

## Backend authentication (Phase 2B)

The backend exposes:

- `POST /api/v1/auth/login` — accepts username/password, returns safe account fields, and sets an opaque server-side session token in an HttpOnly cookie.
- `GET /api/v1/auth/me` — validates the cookie-backed session and returns safe account fields.
- `POST /api/v1/auth/logout` — revokes the current server-side session and clears the cookie.

Passwords are hashed with Argon2id. Only SHA-256 digests of session tokens are persisted. Login errors are generic, and credential/token values are not included in security event metadata or API responses. The configured absolute session lifetime defaults to 480 minutes (`AUTH_SESSION_TTL_MINUTES`); session expiry and revocation are checked server-side.

The cookie defaults to `Secure`, which is appropriate behind HTTPS. For local plain-HTTP development only, set `AUTH_COOKIE_SECURE=false` in the ignored `.env`; do not use that setting in production. Production configuration rejects disabling secure cookies. `SameSite=Lax` is currently used. Before exposing additional cookie-authenticated state-changing endpoints or deploying cross-origin, define and implement the required CSRF/origin and CORS policy.

Only `ADMIN` and `STAFF` are authorization roles. ADMIN-only endpoints require a validated server-side session and ADMIN role. STAFF access is default-deny and requires an explicit active permission grant checked against PostgreSQL on each protected request; permission changes apply immediately. Admin-only functions (`AUDIT_VIEW`, staff/permission management, `SETTINGS_MANAGE`, and `FINANCIAL_APPROVAL`) remain unavailable to STAFF even if a grant is present.

The React frontend provides login, session restoration/logout, ADMIN staff and permission management, patient registration/search, and API-backed dashboard and billing screens. It sends same-origin API requests with browser credentials; it does not store raw passwords or session tokens in local storage. Use the Vite `/api` development proxy and keep production CSRF/origin policy pending until configured and reviewed.

The controlled catalog has 25 codes: `PATIENT_VIEW`, `PATIENT_CREATE`, `PATIENT_UPDATE`, `OPD_VIEW`, `OPD_CREATE`, `OPD_UPDATE`, `IPD_VIEW`, `IPD_CREATE`, `IPD_UPDATE`, `BILLING_VIEW`, `BILLING_CREATE`, `BILLING_UPDATE`, `PAYMENT_COLLECT`, `PHARMACY_VIEW`, `PHARMACY_OPERATE`, `LAB_VIEW`, `LAB_OPERATE`, `REPORTS_VIEW`, `AUDIT_VIEW`, `STAFF_VIEW`, `STAFF_CREATE`, `STAFF_UPDATE`, `PERMISSIONS_MANAGE`, `SETTINGS_MANAGE`, and `FINANCIAL_APPROVAL`. Catalog initialization is an explicit idempotent operation, not an API-startup action.

After confirming `.env` points to the intended development database and the Phase 2A migration is applied, initialize the catalog from the repository root:

```bat
.venv312\Scripts\python.exe -m backend.scripts.seed_permissions
```

The catalog was initialized with 25 definitions in `inba_hospital_dev` during Phase 2C implementation. Re-running the command is safe; it updates catalog descriptions/modules without creating duplicate rows or re-enabling a deliberately disabled permission.

Only when authorized to provision the first administrator, run:

```bat
.venv312\Scripts\python.exe -m backend.scripts.create_admin
```

The command prompts for a username and hidden password/confirmation. It hashes the password with the existing Argon2id utility, serializes provisioning on PostgreSQL, and refuses to create another account when an active ADMIN already exists. Credentials must not be passed as command-line arguments. No account is created automatically. The CLI writes an initial-provisioning security event.

For a forgotten password, first confirm that the repository-root `.env` points to the intended database. Then run this local operator command:

```bat
.venv312\Scripts\python.exe -m backend.scripts.reset_admin_password
```

The command accepts an active ADMIN username only, asks for the username twice, prompts for the new password twice without echo, and applies the existing Argon2id password policy. It revokes that account's existing sessions and records a password-reset security event without recording the password. It does not create accounts, change roles, or reset STAFF accounts. The password cannot be recovered from its stored hash. Never pass the new password as a command-line argument or share it in chat.

ADMIN APIs:

- `POST /api/v1/admin/staff` — create a STAFF account only.
- `GET /api/v1/admin/staff` and `GET /api/v1/admin/staff/{user_id}` — list/read account records; responses omit password hashes.
- `PATCH /api/v1/admin/staff/{user_id}` — update username only; the role is not editable.
- `POST /api/v1/admin/staff/{user_id}/deactivate` and `/activate` — change active status; deactivation revokes sessions and the last active ADMIN cannot be disabled.
- `GET /api/v1/admin/permissions` — list permission definitions.
- `GET /api/v1/admin/staff/{user_id}/permissions` — read a STAFF account's grants.
- `PUT /api/v1/admin/staff/{user_id}/permissions` — replace grants after validating all codes; duplicate and unknown codes are rejected.

Every account/grant change is persisted with a safe security-event entry in the same transaction. The APIs add no schema changes; existing Phase 2A tables are sufficient. All these routes use cookie authentication. `SameSite=Lax` is configured, but production CSRF/origin/CORS policy and login throttling are not yet implemented; do not expose these mutation APIs to untrusted origins or use the application with real hospital data.

## Patient and billing workflows

Patient APIs are permission-protected: `POST /api/v1/patients` registers a patient; `GET /api/v1/patients` searches/paginates; `GET /api/v1/patients/{patient_id}` reads; and `PATCH /api/v1/patients/{patient_id}` updates. Registration uses duplicate safeguards and records the acting account. The frontend patient screen uses these APIs; it does not use sample patient records.

Initial billing APIs under `/api/v1/billing` support drafts, invoice listing/detail, finalization, payments, receipts, and controlled cancellation/refund/credit-note operations. Amounts are calculated server-side with Python `Decimal` and stored as SQL `NUMERIC`; payment retries use idempotency keys. Finalized financial records are not editable as drafts. Refund entries require operator confirmation that the external refund has already been processed; there is no payment gateway, tax calculation, or actual external refund integration. The frontend provides invoice/payment entry and PDF invoice/receipt output.

These features use Alembic revision `0003_patients_billing`, which is current in the development database. Billing uses registered patient IDs, backend Decimal calculations, idempotent payment recording, and server-side authorization. Use a separate approved test database for end-to-end PostgreSQL transaction tests; do not generate persistent test financial records in the shared development database. OPD encounters, IPD/admissions/beds, pharmacy, laboratory, and broader reports are not implemented.

## Tests and syntax checks

```bat
.venv312\Scripts\python.exe -m unittest discover -s tests\backend -p "test_*.py" -v
.venv312\Scripts\python.exe -m compileall -q backend tests\backend
cd frontend
npm run build
```

The backend suite currently contains 61 passing tests. Unit tests use isolated SQLite/mocks where possible. The frontend build runs TypeScript checks and a Vite production build. These checks do not independently prove live PostgreSQL migration/concurrency behavior, production CSRF/rate-limit security, or frontend authorization. A passing unit suite does not prove that local PostgreSQL credentials, role, database, or network connection are configured.

## Troubleshooting

- **`pg_isready` succeeds but `/health/db` returns 503:** the server is accepting TCP connections, but that does not prove the configured role/password/database is valid. Check the local `.env`, role privileges, database name, host, port, and PostgreSQL authentication rules. Never paste the URL/password into a report.
- **`DATABASE_URL` missing or invalid:** confirm `.env` is in the repository root, not under `backend\`; ensure the URL uses `postgresql+psycopg` and a database name.
- **Password contains URL-reserved characters:** percent-encode them before inserting the URL into `.env`; do not include unencoded `@`, `/`, `:`, or `%`.
- **Migration connection fails:** first check `/health/db`, then confirm the role can connect and create objects in the target development database. Do not apply migrations to production from a developer shell.
- **Import/module errors:** run commands from the repository root and use `.venv312\Scripts\python.exe`, not a global Python installation.
- Error responses are intentionally sanitized; inspect local PostgreSQL service logs and local configuration securely rather than enabling SQL echo or logging credentials.

## Configuration principles

- Keep secrets in local environment configuration, never in source control.
- Keep `.env.example` limited to placeholders and safe defaults.
- Default hospital timezone to `Asia/Kolkata`.
- Keep WhatsApp notifications disabled until provider integration and configuration validation are implemented.
- Use synthetic data only in development and tests.

## Resource-conscious development

The target development machine has 8 GB RAM and an Intel i5. Keep the local workflow to the API, PostgreSQL, and frontend development server; avoid requiring heavyweight local infrastructure for the initial milestones.
