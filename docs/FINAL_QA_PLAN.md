# INBA Hospital — Focused End-to-End QA Plan

**Prepared:** 2026-11-07  
**Scope:** Close the six verification gaps listed in `docs/FINAL_IMPLEMENTATION_REPORT.md`.  
**Execution status:** This is a plan only. No tests against PostgreSQL, data writes, migrations, or browser download actions were run while preparing it.

## 1. Safety classification

| Test | Existing development database | Isolated test data/database |
|---|---|---|
| Existing backend `unittest` suite | **Safe to run:** current tests build isolated in-memory SQLite databases/mocks and do not use the configured PostgreSQL database. | Not required. |
| `GET /health`, `GET /health/db`, and OpenAPI read | **Safe, read-only.** Do not include or record connection strings. | Optional. |
| Patient search/list and invoice list | Read-only in database terms, but responses contain patient/financial records. **Do not run for this plan on the development database** because this QA must avoid real patient data. | Use synthetic fixture patients/invoices. |
| Patient registration/search workflow | **Do not run:** registration writes personal data and a security event. | Required. |
| Invoice draft/finalization, payments, refunds/credits | **Do not run:** these create persistent financial records and audit events. | Required. Refund testing also requires an explicitly simulated/confirmed external refund; do not initiate an actual refund. |
| Invoice/payment concurrency | **Do not run:** concurrent writes and idempotency tests create financial records. | Required, on a dedicated PostgreSQL database with synthetic test records only. |
| Invoice/receipt PDF download | The current UI/API would read actual patient/invoice details. **Do not use real development records.** | Required; generate documents only for synthetic records. |
| Admin dashboard | Its count cards call patient/invoice list APIs, which return actual records even though the UI displays totals only. **Do not inspect development records for this test.** | Required for deterministic data/count assertions. |

Never use production data, real patient data, real payment references, or an external payment/refund service. Do not truncate, delete, reset, or clean up rows in the shared development database. The test plan intentionally keeps synthetic QA records in a dedicated database until its owner approves any cleanup.

## 2. Prerequisites and safeguards

1. An operator/DBA provisions a **dedicated disposable QA PostgreSQL database** on a test PostgreSQL server, separate from development and production. Confirm the database name and server before testing. Do not point `.env` at it or overwrite `.env`.
2. The QA database is already prepared at Alembic revision `0003_patients_billing` using an independently approved setup process. This plan does **not** run migrations. Verify the revision read-only with the command below.
3. Configure `DATABASE_URL` as a process-scoped secret for the QA terminal using an approved secret injector or protected environment configuration. Do not put credentials in this document, source control, shell history, task arguments, screenshots, or logs. If it is not possible to confirm the API process is using the isolated DB, stop.
4. Run permission catalog initialization and create a dedicated QA ADMIN only against that isolated database. Use no username/password from a real account. The password prompt is hidden.
5. Use unique synthetic patient details, e.g. `QA Synthetic Patient <run-id>`, synthetic address, and a reserved/test mobile number accepted by the validator. Avoid any real person's name, phone, address, or medical information.
6. Confirm `settings.hospital_name`/`hospital_address` are suitable for QA documents. Do not create a PDF with real patient information.
7. Record request IDs, generated test registration/invoice/receipt numbers, response statuses, and expected numeric totals only. Do not capture session cookies, passwords, database URLs, or real PII.

## 3. Safe baseline checks (no PostgreSQL writes)

From `D:\1.Office\INBA_HOSPITAL`, the existing backend test suite can run without connecting to PostgreSQL:

```bat
.venv312\Scripts\python.exe -m unittest discover -s tests\backend -v
```

In the existing development environment, these are read-only and may be used for basic availability only:

```bat
curl.exe --fail http://127.0.0.1:8000/health
curl.exe --fail http://127.0.0.1:8000/health/db
curl.exe --fail http://127.0.0.1:8000/openapi.json -o NUL
```

Do not call patient or invoice list routes on the development database as part of this QA plan. Existing backend tests have previously reported 61 passing tests, but that is isolated unit/API evidence, not live PostgreSQL verification. Re-run the command above when beginning QA and record its actual result.

After the isolated QA terminal is configured, verify the current migration revision without upgrading anything:

```bat
.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini current
```

Expected: `0003_patients_billing` for the isolated QA database. If any other revision is reported, stop and request an approved database setup; do not run `upgrade`, `downgrade`, or autogenerate.

## 4. Start the API and frontend against the isolated QA database

Run these commands only in a terminal whose process environment has the isolated QA `DATABASE_URL` injected securely. The environment variable takes precedence over the root `.env`.

Terminal 1, repository root:

```bat
cd /d D:\1.Office\INBA_HOSPITAL
.venv312\Scripts\python.exe -m backend.scripts.seed_permissions
.venv312\Scripts\python.exe -m backend.scripts.create_admin
.venv312\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

The seed command is idempotent. The create-admin command is for the fresh isolated DB only; enter a synthetic QA username and use the hidden password prompt. If an active ADMIN already exists, stop and use the already approved QA account rather than creating duplicate accounts.

Terminal 2:

```bat
cd /d D:\1.Office\INBA_HOSPITAL\frontend
npm run dev
```

Open `http://127.0.0.1:5173` and `http://127.0.0.1:8000/docs`. Confirm the frontend's Vite `/api` proxy points to this API process (the repository currently targets `http://127.0.0.1:8000`).

## 5. API test procedure

Use Swagger UI at `/docs` or a local PowerShell session with `Invoke-RestMethod`. Authenticate with the isolated QA ADMIN and keep the cookie/session in memory only. Do not paste credentials or cookie values into a transcript.

Request body templates below use placeholders returned by earlier requests; substitute the synthetic QA response values. The following PowerShell initializes a cookie session and unique synthetic identifiers without writing the password or cookie to disk. Run only after confirming the API is connected to the isolated QA database. `Invoke-RestMethod` calls below are templates and were **not executed** while creating this plan.

```powershell
$apiRoot = 'http://127.0.0.1:8000/api/v1'
$runId = [guid]::NewGuid().ToString('N').Substring(0, 8)
$uniqueDigits = Get-Random -Minimum 1000000 -Maximum 9999999
$session = [Microsoft.PowerShell.Commands.WebRequestSession]::new()
$qaUsername = Read-Host 'Isolated QA ADMIN username'
$securePassword = Read-Host 'Isolated QA ADMIN password' -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
  $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
  $loginBody = @{ username = $qaUsername; password = $password } | ConvertTo-Json
  $login = Invoke-RestMethod -Uri "$apiRoot/auth/login" -Method Post -WebSession $session -ContentType 'application/json' -Body $loginBody
  if ($login.role -ne 'ADMIN' -or -not $login.is_active) { throw 'Expected an active isolated QA ADMIN.' }
} finally {
  if ($passwordPointer -ne [IntPtr]::Zero) {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
  }
  $password = $null
  $loginBody = $null
  $securePassword.Dispose()
}
```

The cookie remains in `$session`; do not print or serialize it.

### A. Patient registration and search

1. `POST /api/v1/patients` with a unique synthetic body:

```json
{
  "name": "QA Synthetic Patient <run-id>",
  "age": 34,
  "gender": "Prefer not to say",
  "mobile_number": "+91 90000 <unique-digits>",
  "address": "Synthetic QA address; no real patient information",
  "emergency_contact": null
}
```

   **Expect:** HTTP `201`; `id` is a UUID; `registration_number` is generated; submitted synthetic details round-trip; no password/hash/token fields are returned.
2. `GET /api/v1/patients?query=<registration_number>&limit=10&offset=0`.
   **Expect:** HTTP `200`, `total` includes the new test record, and the matching patient ID and registration number are returned.
3. Repeat with the unique synthetic name and mobile query. **Expect:** the same patient is found; no duplicate is created.
4. `POST /api/v1/billing/invoices` with a random nonexistent `patient_id`. **Expect:** `404`, no invoice row; then continue only with the registered synthetic `patient_id`.

PowerShell examples after a session is established:

```powershell
$base = $apiRoot
$patientBody = @{
  name = "QA Synthetic Patient $runId"
  age = 34
  gender = 'Prefer not to say'
  mobile_number = "+91 90000 $uniqueDigits"
  address = 'Synthetic QA address; no real patient information'
  emergency_contact = $null
} | ConvertTo-Json
$patient = Invoke-RestMethod -Uri "$base/patients" -Method Post -WebSession $session -ContentType 'application/json' -Body $patientBody
$search = Invoke-RestMethod -Uri "$base/patients?query=$([uri]::EscapeDataString($patient.registration_number))&limit=10&offset=0" -WebSession $session
```

### B. Invoice creation, calculations, and numbering

1. `POST /api/v1/billing/invoices` for the synthetic patient with:

```json
{
  "patient_id": "<synthetic-patient-uuid>",
  "items": [
    {
      "description": "QA consultation",
      "category": "Consultation",
      "quantity": 2,
      "unit_price": "125.50"
    }
  ],
  "discount": "1.00"
}
```

   **Expect:** HTTP `201`, `status = DRAFT`, `invoice_number = null`, `subtotal = 251.00`, `tax_amount = 0.00`, `total = 250.00`, and `outstanding_balance = 250.00`. Confirm the server ignores/rejects any attempt to send client-computed total fields (`extra=forbid`).
2. `POST /api/v1/billing/invoices/{id}/finalize`.
   **Expect:** HTTP `200`, `status = FINALIZED`, unique number matching `INB/YYYY-YY/NNNNNN`, payment status `UNPAID`. Verify a repeated finalize is rejected with `409` and does not change the invoice.
3. `PATCH /api/v1/billing/invoices/{id}` after finalization.
   **Expect:** `409`; finalized items/totals remain unchanged.
4. Repeat create/finalize for another synthetic draft in the same fiscal period. **Expect:** a different invoice number; do not assume there are no gaps.
5. List via `GET /api/v1/billing/invoices?query=<invoice-number>` and read via `GET /api/v1/billing/invoices/{id}`. **Expect:** persisted synthetic patient, line items, amounts, status, and invoice number match API results above.

### C. Partial, multiple, duplicate, and over-collection payments

Use a **separate finalized synthetic invoice** with total `100.00`, and new UUID idempotency keys:

1. `POST /api/v1/billing/invoices/{id}/payments`, amount `30.00`, method `Cash`.
   **Expect:** HTTP `200`, one receipt, `PARTIALLY_PAID`, paid `30.00`, due `70.00`.
2. Retry the identical body with the exact same idempotency key.
   **Expect:** HTTP `200` with the same payment/receipt identifiers; payment count stays one.
3. Reuse that key with a different amount/method.
   **Expect:** HTTP `409`; no extra payment.
4. Collect `20.00` with a fresh key and method `UPI`.
   **Expect:** two recorded payments, paid `50.00`, due `50.00`, status `PARTIALLY_PAID`.
5. Collect the remaining `50.00` with a fresh key and method `Card`.
   **Expect:** three payments, paid `100.00`, due `0.00`, status `PAID`.
6. Attempt any positive additional payment.
   **Expect:** HTTP `409`; amount paid remains `100.00`.
7. `GET /api/v1/billing/receipts/{receipt_number}` for each payment.
   **Expect:** matching synthetic invoice/patient, payment method/amount, collector, and updated remaining balance.

No gateway, card processor, UPI transfer, or external refund is used. Only record synthetic amounts as if already collected for the test.

### D. Invoice-number and payment concurrency

Run only against the isolated QA PostgreSQL database, never SQLite or the shared development database. Use two independent authenticated clients/connections.

1. Create two separate synthetic drafts in the same fiscal period. Submit the two finalize requests at the same time (two browser/API clients or two concurrent local HTTP clients).
   **Expect:** both return successfully; the invoice numbers are distinct and both persist. Verify with two `GET /api/v1/billing/invoices/{id}` requests and a filtered invoice list.
2. Create and finalize another synthetic invoice of `100.00`. Submit two simultaneous payment requests, each `60.00`, with **different** idempotency keys.
   **Expect:** exactly one request succeeds and the other returns `409`; persisted payments sum to `60.00`; balance is `40.00`; there is one payment row and one receipt.
3. Repeat the race with a fresh invoice and request payload only if the first run's records are preserved and uniquely identified. Do not delete rows to reset the test.

Capture start/end timestamps and both response codes. A sequential replay test does not substitute for this concurrency check. The existing suite checks PostgreSQL lock SQL compilation and SQLite behavior but does not exercise concurrent live PostgreSQL transactions.

No live PostgreSQL concurrency runner is currently configured. For each race, use two independent authenticated API clients (for example, two Swagger/browser sessions or an approved local HTTP test harness) and dispatch the two requests simultaneously. Do not put cookie values in command-line arguments, job arguments, shell history, or logs. Capture each actual HTTP status and response; do not treat a timeout or generic client error as the expected `409`. After both requests complete, verify persisted invoice/payment state with authenticated GET requests.

### E. Invoice and receipt PDF downloads in a browser

1. Keep the synthetic invoice finalized and select it through Billing → Invoice history. Confirm the details panel displays the invoice number and the **Invoice PDF** button.
2. Use the actual browser download control. **Expect:** one `.pdf` file is saved, opens in a PDF viewer, is A4, and contains only the configured hospital identity and synthetic invoice/patient data. Confirm invoice number, items, subtotal, discount, tax (zero/disabled), total, paid, and balance match API values.
3. From the synthetic invoice's payment history, use the receipt PDF action. **Expect:** one `.pdf` file is saved and opens; verify receipt number, amount/method, patient registration number, invoice number, collector, and remaining balance.
4. Confirm filenames are non-empty, no browser-console error occurs, and a failed logo/PDF request is shown to the operator rather than reported as success.
5. Do not attach PDFs or screenshots containing real patient or financial information. Use synthetic values only.

The UI only exposes the invoice PDF action after selecting a persisted invoice that has an invoice number. Draft invoices cannot be treated as finalized invoice documents. The prior QA already exercised synthetic PDF byte generation/A4 content, but browser-native downloading remains a separate verification step.

### F. Admin Dashboard

Use the isolated DB and synthetic QA ADMIN:

1. Record baseline values from `GET /api/v1/patients?limit=1` and `GET /api/v1/billing/invoices?limit=1` (`total` fields).
2. Open `/` in the frontend and wait for loading to finish. **Expect:** Patients and Invoices cards equal those two API totals, current signed-in QA username is shown, and no fabricated fallback totals are displayed.
3. Register one additional synthetic patient and save one additional invoice draft. Refresh `/`. **Expect:** corresponding card values increase by one after the requests complete.
4. Verify the billing chart has 7 India-calendar dates and reports finalized invoice totals and collected payments on their respective dates; drafts and cancelled invoices are excluded.
5. Verify the patient chart has 8 Monday-starting weeks and counts registrations by their India-local creation date.
6. If testing STAFF, use a dedicated synthetic STAFF account. Without view grants, the corresponding chart and count should display `Restricted`; grant only `BILLING_VIEW` and verify billing is available while patient trend remains restricted, then grant `PATIENT_VIEW` and verify patient trend becomes available. Do not grant unrelated permissions.
7. Check browser console/network for failed requests. Count cards still call the patient and invoice list APIs (limit 1); graph data comes from `/api/v1/dashboard/billing-trend` and `/api/v1/dashboard/patient-trend`.

## 6. Completion record and stop conditions

Record each case as **PASS**, **FAIL**, or **BLOCKED**, with UTC/local timestamp, isolated database identifier (not connection string), synthetic record IDs, response codes, and expected/actual totals. No test result should be marked PASS until executed and observed.

Stop immediately if:

- The API DB target cannot be confirmed as isolated QA.
- A request returns a patient or invoice that is not part of the synthetic test run.
- A test unexpectedly changes an existing record, produces duplicate financial records, or returns an inconsistent balance.
- A real payment, refund, patient contact, or production service would be involved.
- The database is not already at the expected schema revision.

Do not run a migration, delete/truncate/reset tables, or modify application source code during this QA. Preserve test records; cleanup requires a separately approved isolated-DB disposal/cleanup procedure.

## 7. Source and current evidence reviewed

- Billing routes/services/repository/models: `backend/app/modules/billing/`.
- Patient routes/services/schemas: `backend/app/modules/patients/`.
- Dashboard implementation: `frontend/src/features/dashboard/DashboardPage.tsx`.
- Billing UI/PDF implementation: `frontend/src/features/billing/BillingPage.tsx` and `billingPdf.ts`.
- Existing isolated tests: `tests/backend/test_patients_billing.py`.
- Environment and proxy setup: `backend/app/core/config.py`, `backend/app/core/database.py`, and `frontend/vite.config.ts`.
- Prior implementation/QA evidence: `docs/implementation-status.md`, `docs/development-setup.md`, `docs/FINAL_IMPLEMENTATION_REPORT.md`, and `docs/billing-qa-report.md`.
