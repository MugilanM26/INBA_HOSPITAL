# INBA Hospital V1 - Fresh Windows 11 Setup

This guide installs the current V1 on a fresh Windows 11 computer for local
development or demonstration. It uses a local PostgreSQL database and serves
the built web app through FastAPI. Docker is not required.

This is **not a production deployment guide**. Keep the service on this
computer (`127.0.0.1`), use synthetic data only, and do not expose it to a
hospital network or use it for real patient care.

## 1. Install prerequisites

Install:

- Git
- 64-bit Python 3.12
- PostgreSQL 18
- Node.js LTS (20 or later)

Open PowerShell and verify:

```powershell
git --version
py -3.12 --version
node --version
npm --version
psql --version
```

If `psql` is not on `PATH`, use the SQL Shell (psql) installed with PostgreSQL
or run `psql.exe` from the PostgreSQL `bin` folder.

## 2. Get the project

Clone the authorized repository, or copy the V1 source to the new computer.
Do not copy the old `.venv312`, `frontend\node_modules`, or `.env`.

For a Git clone:

```powershell
git clone https://github.com/MugilanM26/INBA_HOSPITAL.git D:\INBA_HOSPITAL
Set-Location D:\INBA_HOSPITAL
```

If repository access is restricted, use the account approved for this project.

## 3. Create a local PostgreSQL database

Make sure the PostgreSQL service is running. Connect to its administrative
database using the PostgreSQL administrator account:

```powershell
psql -U postgres -d postgres
```

At the `psql` prompt, create a dedicated application role and an empty V1
database. Set the role password through the hidden prompt:

```sql
CREATE ROLE inba_dev LOGIN;
\password inba_dev
CREATE DATABASE inba_hospital_dev OWNER inba_dev;
\q
```

If the role or database already exists, inspect it and reuse or deliberately
correct it; do not drop an existing database as a setup shortcut.

## 4. Configure the backend

From the repository root:

```powershell
Copy-Item .env.example .env
notepad .env
```

In the ignored local `.env` file:

1. Set `DATABASE_URL` to the new database and role. URL-encode special
   characters in the password:

   ```text
   DATABASE_URL=postgresql+psycopg://inba_dev:<URL-ENCODED-PASSWORD>@127.0.0.1:5432/inba_hospital_dev
   ```

2. Add this local HTTP setting so the browser can use the authentication
   cookie:

   ```text
   AUTH_COOKIE_SECURE=false
   ```

Keep `APP_ENV=development` and `APP_TIMEZONE=Asia/Kolkata`. Never commit `.env`
or share its database password.

Create the isolated Python environment and install the pinned backend
dependencies:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r backend\requirements.txt
```

## 5. Build the web app

From the repository root:

```powershell
Set-Location frontend
npm ci
npm run build
Set-Location ..
```

The build is served by FastAPI; you do not need to keep a separate frontend
development server running.

## 6. Initialize the database and administrator

Before migrating, confirm `.env` points to the new, empty
`inba_hospital_dev` database. Then run:

```powershell
.\.venv312\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv312\Scripts\python.exe -m backend.scripts.seed_permissions
.\.venv312\Scripts\python.exe -m backend.scripts.create_admin
```

The last command prompts for an ADMIN username and password without displaying
the password. Choose a password of at least 12 characters, keep it unique, and
store it in the hospital's approved password manager. Do not pass passwords on
the command line.

## 7. Start and verify V1

From the repository root, start the API and leave this PowerShell window open:

```powershell
.\.venv312\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` and sign in with the ADMIN account created above.
Verify these checks:

- `http://127.0.0.1:8000/health` reports application health.
- `http://127.0.0.1:8000/health/db` reports database connectivity.
- The dashboard loads its patient and billing trends after sign-in.

To stop the server, press `Ctrl+C` in the PowerShell window. To restart it,
run the Uvicorn command again.

## 8. Optional verification

From the repository root:

```powershell
.\.venv312\Scripts\python.exe -m unittest discover -s tests\backend -v
Set-Location frontend
npm run build
Set-Location ..
```

## V1 boundary and data notes

The implemented V1 includes authentication and staff permissions, patient
registration/search, initial billing and payments, and dashboard trends.
OPD encounters, IPD/admissions/beds, pharmacy, laboratory, tax/payment-gateway
integration, and broader reporting are not included.

A fresh installation starts with a new, empty database and a newly created
ADMIN account; demo records from another computer are not included or copied.
Transfer existing data only through a separately planned and verified database
backup/restore.

This local setup does not configure HTTPS, LAN access, production secrets,
login throttling, production CSRF/origin controls, monitoring, or tested
backups. Do not use it as a production hospital deployment.
