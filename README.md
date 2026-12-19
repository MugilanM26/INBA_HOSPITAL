# INBA Hospital Management System

Production-oriented hospital management system foundation for a general hospital in India.

## Project status

The initial FastAPI backend foundation is in place, including a `GET /health` endpoint. Database tables, migrations, hospital workflows, patient data, and production credentials have not been added.

## Approved architecture

- Modular monolith: FastAPI backend and React with TypeScript frontend.
- Python 3.12, PostgreSQL, SQLAlchemy 2, and Alembic.
- Windows 11 direct-install development; Docker is not required.
- Local hospital server deployment with encrypted cloud backups.
- Hospital timezone: `Asia/Kolkata`.
- WhatsApp bill notifications are OFF by default and require complete API configuration before enabling.

## Development setup

The FastAPI foundation and `GET /health` endpoint are implemented. Broader hospital modules and workflows remain future work. See [docs/development-setup.md](docs/development-setup.md) for the local setup.

## Architecture

See [docs/architecture.md](docs/architecture.md) for module boundaries, security principles, and deployment direction.

## Initial roles

Admin, Receptionist, Doctor, Nurse, Pharmacist, Lab Technician, and Accountant. Permissions will be defined explicitly as implementation proceeds.

## Invoice numbering

Provisional format: `INB/YYYY-YY/000001`. The format must remain configurable; the final numbering policy requires hospital accountant approval before production use.
