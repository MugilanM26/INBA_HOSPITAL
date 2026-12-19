# INBA Hospital LAN Deployment Design

**Status:** Design plus a small application change — FastAPI can now serve the built SPA when `frontend/dist` exists. No LAN service, database, TLS, firewall, or host configuration has been changed.  
**Target:** One dedicated Windows 11 hospital server, accessed by authorized client PCs on the hospital LAN.  
**Not production approval:** This design is not a deployment or production-readiness certification.

## 1. Findings from the current implementation

### Application and routing

- `backend/app/main.py` creates the FastAPI application and registers health, authentication, ADMIN, patient, and billing routers. It now also registers the frontend static serving helper after the API routers.
- API paths are under `/api/v1`; liveness is `/health`, and database readiness is `/health/db`.
- FastAPI's default interactive documentation and OpenAPI routes are enabled. The production implementation should decide whether to disable them or restrict them to authorized/admin access.
- The lifespan disposes the SQLAlchemy engine on shutdown. It does not currently verify database readiness at application startup.

### Frontend build and API addressing

- `frontend/package.json` defines `npm run build`, which runs TypeScript checks and `vite build`.
- `frontend/vite.config.ts` does not set a `build.outDir`; Vite therefore uses its default output directory, `frontend/dist`. It also configures a development-only `/api` proxy to `http://127.0.0.1:8000`.
- `frontend/src/services/api.ts` sends requests to relative `/api/v1...` URLs with credentials included. It has no production API base URL override, which is useful for same-origin hosting.
- Vite's production output includes `index.html`, compiled assets under `/assets`, and files from `frontend/public/` at the output root. The current source `frontend/index.html` references a development demonstration description; the production document metadata should be reviewed before release.
- **Vite dev server is not a production hosting option.** It is only for local development.

### Can FastAPI serve the production React build?

Yes. The same-origin approach fits the existing relative API URLs. `backend/app/web.py` now serves `frontend/dist/index.html`, serves only the generated `/assets` directory, and returns the entry point for the known routes `/login`, `/patients`, `/billing`, and `/staff`. If the build is absent the helper adds no frontend routes; if `index.html` exists but `assets/` is missing, application startup fails rather than serving an incomplete frontend. The entry point is sent with `Cache-Control: no-cache`.

The implementation deliberately:

1. Requires a built `frontend/dist/index.html` and `frontend/dist/assets/` for the frontend to be served.
2. Uses Starlette `StaticFiles` MIME handling for generated assets and avoids caching the entry point.
3. Supports the currently declared client-side paths and browser refresh on those routes.
4. Preserves `404` responses for unknown API and frontend paths rather than returning HTML as a catch-all.
5. Serves only the build's assets directory, not the repository root.
6. Resolves the build directory relative to `backend/app/main.py`, not the operator's current working directory.

Focused tests cover the root and known SPA routes, a generated asset, missing build output, unknown API/client paths, and an asset path traversal attempt. This does not implement TLS, a reverse proxy, Windows service lifecycle, or prove that an IIS configuration works.

### Database settings and health semantics

- `backend/app/core/config.py` loads settings from environment variables and the repository-root `.env` using Pydantic Settings. `DATABASE_URL` is validated as a PostgreSQL Psycopg URL and its representation is hidden from settings output.
- `backend/app/core/database.py` creates a SQLAlchemy engine lazily with bounded pooling, timeout, recycle, and pre-ping settings. It does not start PostgreSQL.
- The launcher must not echo or log the DSN, password, environment dump, or raw database exception. A helper may check that required configuration exists without printing its value.
- `GET /health` only means the FastAPI process can answer. It deliberately does not require the database.
- `GET /health/db` executes `SELECT 1`; HTTP 200 means the configured application database is reachable for a trivial query. HTTP 503 means it is not. It does **not** prove Alembic is at the expected revision, permissions are correct, billing works, or that the system is ready for hospital operations.
- Startup should wait for both local HTTP liveness and database readiness. The operator status tool should report them separately and avoid detailed DB errors.

### PostgreSQL Windows service discovery

PostgreSQL's service name depends on installed version and packaging; do not assume a name such as `postgresql-x64-18`. During installation planning, an administrator must inspect and record the exact service name, executable/data directory, startup type, run-as identity, port, and database version for the dedicated host. Commands for that separate, approved setup task:

```powershell
Get-Service -Name '*postgres*'
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -match 'postgres' -or $_.DisplayName -match 'postgres' } |
  Select-Object Name, DisplayName, State, StartMode, StartName, PathName
```

`PathName` and host configuration are machine details; inspect locally and do not paste them into logs/issues without review. If multiple PostgreSQL services are installed, the future launcher must select an explicitly configured exact service name and refuse ambiguous discovery. Starting/stopping a Windows service may require an elevated operator or an appropriately delegated service-control identity. Do not grant the hospital operator broad local-administrator rights solely for convenience without security review.

Before starting FastAPI, wait for the configured PostgreSQL service to be `Running` and accepting local connections (for example via the installed `pg_isready.exe`), then let the backend's `/health/db` check validate the actual configured application credentials. `pg_isready` alone does not validate the application username/password/database. Do not start a DB service or run any service discovery/start command as part of this document's preparation.

## 2. Recommended deployment architecture

### Preferred: HTTPS reverse proxy in front of one same-origin application

1. Build the React production assets to `frontend/dist` during an approved release procedure.
2. FastAPI serves the build and API on loopback only, for example `127.0.0.1:8000`.
3. A managed Windows HTTPS reverse proxy (for example, IIS with the required reverse-proxy components, or another approved maintained proxy) listens on the LAN HTTPS endpoint and forwards requests to loopback FastAPI.
4. The proxy uses a certificate trusted by all hospital client PCs. The browser visits one origin, e.g. `https://hospital-server.<approved-internal-domain>/`; relative `/api/v1` requests and secure cookies remain same-origin.
5. Configure trusted forwarded headers only from the local proxy. Do not trust arbitrary client-provided `X-Forwarded-*` headers.

This separates LAN-facing TLS/firewall responsibilities from the Python app and keeps the Uvicorn listener off the LAN. Select and test a proxy before implementation; IIS/reverse-proxy features and certificates are not currently configured by this repository.

### Alternative: Uvicorn directly on the LAN with TLS

If a reverse proxy is not selected, Uvicorn can be bound to a LAN interface (or `0.0.0.0`) with an approved TLS certificate and private key, and FastAPI can serve the static frontend on the same origin. This exposes the application listener directly and makes certificate renewal, TLS settings, firewall scope, and service supervision part of the application deployment. Do not bind plain HTTP to the LAN for authentication: production settings require `AUTH_COOKIE_SECURE=true`, and the session cookie must travel over HTTPS.

### Keep PostgreSQL private

- PostgreSQL should listen only on loopback for this single-host application unless an explicitly reviewed architecture requires otherwise.
- Keep TCP 5432 blocked by Windows Firewall from all hospital client subnets. Do not publish PostgreSQL through NAT/router rules.
- The only LAN inbound application port should be the selected HTTPS endpoint (normally TCP 443), scoped to the hospital's private network/profile and approved client subnet.
- The backend-to-PostgreSQL connection remains local to the server and is not exposed to browser clients.

## 3. Network, certificate, and client requirements

- Give the server a DHCP reservation or approved static IP and preferably an internal DNS name. Avoid relying on an address that can change silently.
- Reserve the application address/port in the network plan. The router should not forward the service from the public Internet.
- Use Windows Firewall's **Private** profile and a narrowly scoped inbound rule for the HTTPS listener from the hospital LAN subnet only. Do not enable a broad `Any`/Public rule. Keep PostgreSQL port 5432 blocked from client PCs.
- Issue a TLS certificate whose SAN contains the DNS name used by clients; distribute/trust its issuing internal CA on managed client PCs, and define renewal and expiry alerting. Users should not be trained to bypass browser certificate warnings.
- Provide client PCs with a supported, patched browser and the approved internal URL. Ensure LAN DNS, routing, firewall, and time synchronization work. The server and client machine clocks should be correct.
- Cookie authentication uses `HttpOnly`, `SameSite=Lax`, and secure-cookie configuration. No production exception to secure cookies should be introduced to make HTTP work.

## 4. Future deployment files

These are design targets, **not files created in this inspection**:

| File/path | Responsibility |
|---|---|
| `START_HOSPITAL.bat` | Thin operator entry point. Resolve its own directory, call the helper, keep the console open for status/error messages, and return a meaningful exit code. Must not contain credentials. |
| `STOP_HOSPITAL.bat` | Ask the helper/service manager to stop the app gracefully, wait for termination, and show whether PostgreSQL was intentionally left running. |
| `HOSPITAL_STATUS.bat` | Call the helper's read-only status command; show PostgreSQL service state, backend process/service state, local liveness/readiness results, LAN URL, and log location without showing secrets. |
| `backend/scripts/hospital_launcher.py` (or equivalent) | Own preflight, exact PostgreSQL service-name validation/start, application-service lifecycle, readiness polling, duplicate prevention, safe logging, URL discovery, and operator messages. Keep service-control actions explicit and auditable. |
| `logs/` | Runtime logs with ACLs, rotation/retention, and disk-space controls. Store sanitized launcher/service output only; do not log patient/API bodies, credentials, cookies, or connection strings. This directory does not exist by virtue of this design. |
| Windows service wrapper configuration | Proposed managed service for the API process (e.g. a reviewed WinSW/NSSM alternative), installed/configured once by an administrator. The wrapper must use `.venv312`'s explicit interpreter, no `--reload`, a predictable working directory, restart policy, graceful stop timeout, and log rotation. Decide wrapper and version before implementation. |
| Proxy configuration | HTTPS binding/certificate and same-origin reverse proxy configuration. Store/manage it under the selected Windows web-server approach, not as secrets in the repository. |

Prefer the Windows Service Control Manager plus a reviewed service wrapper over fragile `start /b`, window-title matching, or blindly killing a PID. The helper should verify the actual executable/service identity before acting. A lock/mutex and service state should prevent duplicate starts. The user-facing batch files should not independently spawn untracked Uvicorn processes.

## 5. Exact intended startup and shutdown sequences

### Startup: `START_HOSPITAL.bat`

1. Resolve the project/deployment root from `%~dp0`; change to it. Verify the configured Python environment, application files, required settings, built `frontend/dist/index.html`, proxy/certificate configuration, and log-directory permissions. Report missing items without printing values/secrets.
2. Acquire the launcher/service singleton. If already running, do not launch a second process: run local status/readiness checks and display the existing URL.
3. Discover only the explicitly configured PostgreSQL Windows service name. If it is absent or ambiguous, fail with instructions to have an administrator configure it. If stopped, start that exact service only when authorized; never change startup type automatically.
4. Wait with a bounded timeout for the service and local PostgreSQL readiness. Timeout produces an actionable operator message and a sanitized log entry.
5. Confirm the application database configuration is present without displaying its DSN. Start the API service using the explicit `.venv312\Scripts\python.exe`, Uvicorn production mode (no reload), approved host/port, and the trusted TLS/proxy configuration. FastAPI serves the already-built React assets; the Vite server is not started.
6. Poll `http://127.0.0.1:<backend-port>/health`, then `.../health/db`, with a fixed timeout/backoff. A failed DB check must mark startup unsuccessful even if liveness answers. Do not declare schema-current or functional billing readiness based only on `SELECT 1`.
7. Verify the HTTPS endpoint through the configured proxy using the server URL and expected health response. Do not expose a credential or DB detail in the response.
8. Print a clear result, HTTPS LAN URL (DNS and/or reserved IP), local health status, and log path. On failure, identify which phase failed and provide the next operator action.

The PostgreSQL service should normally remain running after the app stops, since it is managed independently and may be needed for recovery/maintenance. The launcher must not stop unrelated services.

### Shutdown: `STOP_HOSPITAL.bat`

1. Verify the configured app service/process identity; if already stopped, report idempotent success.
2. Request graceful service shutdown through the Windows Service Control Manager/wrapper. Allow Uvicorn to stop accepting new requests, finish in-flight requests within the configured grace period, run FastAPI lifespan cleanup, and dispose the SQLAlchemy engine.
3. Wait and confirm the process has stopped. If graceful shutdown times out, report the condition and provide an administrator escalation procedure; do not silently force-kill or terminate an unverified PID.
4. Leave PostgreSQL and the HTTPS proxy running by default. Stopping either is a separate, explicitly authorized operation.

### Status: `HOSPITAL_STATUS.bat`

Report configured service states, Uvicorn service state, local `/health` liveness, local `/health/db` readiness, proxy HTTPS response, configured LAN URL, and recent sanitized log locations. A DB 503 is “database not ready,” not “API down.” Do not query or display patient data, credentials, cookies, or database connection information.

## 6. Startup failure handling, logs, and operations

- Return distinct nonzero exit codes for missing build/configuration, missing/ambiguous PostgreSQL service, service-start failure, database timeout, API startup failure, and HTTPS/proxy failure.
- Bound all waits and retries. Do not loop forever or present success after a failed readiness check.
- Log timestamp, phase, component, sanitized result, and correlation/process identifier. Never log `DATABASE_URL`, environment dumps, login bodies, session cookies, passwords, patient payloads, or financial payloads.
- Apply log ACLs for the service account and approved administrators; rotate by size/age, define retention and disk-pressure alerts, and do not store logs under a web-served directory.
- Use a dedicated least-privilege Windows service identity where practical. Restrict write access to application binaries, `.env`, certificates/private keys, service definitions, and logs.
- Have a documented backup/restore and patching procedure before storing real hospital records. No backup automation or restore drill is currently configured.
- The service should use a production configuration (`APP_ENV=production`) and secure cookies. Current source rejects disabling `AUTH_COOKIE_SECURE` in production; HTTPS must work before switching to production auth settings.

## 7. Implementation plan

1. **Deployment decisions:** confirm server hardware/Windows edition, PostgreSQL service/version/port, internal DNS and reserved address, HTTPS certificate/CA, firewall subnet, reverse proxy choice, service wrapper, service identities, ports, log retention, backup owners, and support/rollback contacts.
2. **Harden app configuration:** add explicit production/static-build path and service host/port settings as needed; define production docs/OpenAPI policy; confirm cookie/proxy settings; ensure readiness behavior and sanitized operator errors.
3. **Serve the SPA safely:** constrained static serving and known-route fallback are implemented in `backend/app/web.py`; focused backend tests cover these routes. Verify again against the release build and selected HTTPS proxy before deployment.
4. **Build release artifact:** run frontend typecheck and production build in a controlled release process; verify the generated assets and version; deploy immutable/ACL-protected frontend and backend files. Do not build via Vite dev server at runtime.
5. **Install services/proxy once:** administrator configures the selected API service wrapper and HTTPS reverse proxy/certificate. Restrict Uvicorn to loopback when proxied; configure trusted proxy headers only from the proxy.
6. **Implement launcher helper and batch wrappers:** add the startup/stop/status helper, exact PostgreSQL service configuration, singleton protection, bounded readiness polling, sanitized logs, exit codes, and grace-period shutdown. Do not place secrets in batch files.
7. **Offline/integration test on a non-production host:** test duplicate launches, service already running/stopped, permission-denied service start, missing env/build/certificate, PostgreSQL unavailable/wrong credentials, API crash, DB timeout, proxy failure, SPA deep-link refresh, API unknown-route 404, graceful stop with an in-flight request, reboot recovery, and log rotation.
8. **LAN security test:** confirm only HTTPS is reachable from approved client subnet; verify certificate trust/renewal; confirm port 5432 is unreachable from clients and PostgreSQL listens only locally; confirm no public router forwarding; inspect docs/OpenAPI access policy.
9. **Operational acceptance:** use synthetic accounts/data, verify login/session, one synthetic patient and billing workflow only in an isolated approved test database, rehearse backup restore, document rollback, and obtain hospital IT/security/operations sign-off before real data.

No phase above should be called complete until its commands/tests run on the intended server and the evidence is recorded. Do not claim production readiness from a successful local startup alone.

## 8. Files inspected for this design

- `backend/app/main.py`
- `backend/app/web.py`
- `backend/app/api/health.py`
- `backend/app/core/config.py`
- `backend/app/core/database.py`
- `backend/app/modules/auth/router.py`
- `frontend/vite.config.ts`
- `frontend/package.json`
- `frontend/tsconfig.json`
- `frontend/index.html`
- `frontend/src/services/api.ts`
- `.env.example` (template inspected; no secret values copied)
- `docs/deployment.md`
- `docs/backup-and-restore.md`
- `docs/implementation-status.md`
- `tests/backend/test_frontend.py`

