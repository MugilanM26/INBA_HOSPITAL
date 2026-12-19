# Deployment plan

## Target

The production target is a local hospital server. Deployment must remain portable and must not depend on Docker. Exact operating system, hardware sizing, network topology, service supervisor, and cloud backup provider are deployment decisions to confirm before production rollout.

## Planned deployment components

- FastAPI application running as a supervised service with restart-on-failure and managed logs.
- PostgreSQL hosted as a managed local service, with database network access restricted to the application host and authorized administration paths.
- Built React frontend served over HTTPS through the hospital's selected web server or hosting arrangement.
- Configuration and secrets provided outside the repository, with separate development and production values.
- Scheduled encrypted database backups transferred to the approved cloud destination.

## Release controls

Before production, define supported versions, patching ownership, TLS certificate renewal, firewall rules, access procedures, log retention, backup retention, and incident contacts. Apply database schema changes through reviewed Alembic migrations after implementation begins. Verify backups by restoring them to a separate environment before relying on them.

This document is a plan, not a configured production deployment. No production credentials, patient records, database, or cloud destination are configured by the project foundation.
