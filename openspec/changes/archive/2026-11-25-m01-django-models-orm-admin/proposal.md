# Proposal: Milestone M1 — Django Domain Apps, ORM Models, Migrations, Admin & Factories

## Why

ScanLog's five domain verticals (`accounts`, `credentialing`, `scans`, `reviews`, `audit`) require strongly typed, migration-backed PostgreSQL/Django ORM models, admin backoffice registrations, and `factory_boy` test factories (`ADR-0004`, `ADR-0007`, `ADR-0008`, `ADR-0009`) before we layer authentication/permissions (`M2`) and REST endpoints (`M3`).

## What Changes

- Create five modular Django apps in `backend/`: `accounts`, `credentialing`, `scans`, `reviews`, and `audit`, registered in `INSTALLED_APPS` with `AUTH_USER_MODEL = "accounts.User"`.
- Implement domain models matching `CONTEXT.md` vocabulary:
  - `accounts`: `User` (UUID PK, `Role` choices synced with Django Groups) and `Cohort` (learners, reviewers, program director).
  - `credentialing`: `ScanType`, `Rubric`, `RubricCriterion`, and `CredentialingThreshold` (labeled as illustrative examples).
  - `scans`: `Clip` (quarantine/pipeline status, S3 keys, telemetry, reviewer assignment) and `RedactionBox` (normalized `[0, 1]` coordinates without storing raw OCR PHI strings).
  - `reviews`: `Review` (rubric criterion scores + deterministic adequacy evaluation) and threaded timestamp-pinned `FeedbackNote`.
  - `audit`: append-only `AuditEvent` rejecting in-place mutation or deletion.
- Generate initial Django migrations (`makemigrations`) and enable real migration execution in `pytest`.
- Configure `django.contrib.admin` across all five apps (including read-only `AuditEventAdmin`).
- Build `backend/tests/factories.py` with `factory_boy` factories for every core entity.
- Author `learn/01-django-models-orm-admin.md`.

## Non-goals

- REST API serializers, ViewSets, or URL routes (`M3`).
- DRF permission classes and HTTP auth endpoints (`M2`).
- Celery task execution or S3 presigned URL generation (`M4`).

## Capabilities

### New Capabilities
- `domain-models`: Core data model, relational constraints, rubric pass/fail evaluation, credentialing eligibility rules, append-only audit immutability, and Django Admin registrations.

### Modified Capabilities

## Impact

- Backend settings: `backend/config/settings.py` (`INSTALLED_APPS`, `AUTH_USER_MODEL`), `backend/pyproject.toml` (enable migrations in pytest).
- New Django apps: `backend/{accounts,credentialing,scans,reviews,audit}/` (`models.py`, `admin.py`, `apps.py`, `migrations/0001_initial.py`).
- Test infrastructure: `backend/tests/factories.py`, `backend/tests/test_models.py`.
- Learning harness: `learn/01-django-models-orm-admin.md`.
