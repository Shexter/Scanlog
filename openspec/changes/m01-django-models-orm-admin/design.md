# Design: Milestone M1 — Django Domain Apps, ORM Models, Admin & Factories

## Context

See `proposal.md`, `CONTEXT.md`, and `ADR-0004` / `ADR-0007` / `ADR-0008` / `ADR-0009` in `DECISIONS.md`. Because Django requires `AUTH_USER_MODEL` to be configured before running the very first `migrate`, all five apps and `accounts.User` land together in `M1`.

## Goals / Non-Goals

**Goals:**
- Five clean, flat Django app packages inside `backend/`:
  - `backend/accounts/{apps,models,admin,migrations/0001_initial}.py`
  - `backend/credentialing/{apps,models,admin,migrations/0001_initial}.py`
  - `backend/scans/{apps,models,admin,migrations/0001_initial}.py`
  - `backend/reviews/{apps,models,admin,migrations/0001_initial}.py`
  - `backend/audit/{apps,models,admin,migrations/0001_initial}.py`
- Reusable `factory_boy` factories in `backend/tests/factories.py`.
- Strict TDD commit split: commit `backend/tests/test_models.py` (failing) before implementing the models/migrations/admin that turn all model, constraint, rubric, and immutability tests green.

**Non-Goals:**
- HTTP endpoints, serializers, or view permission classes (`M2`–`M3`).

## Decisions

### 1. Group Sync via Explicit Method (`sync_role_group`) Over Implicit `post_save` Signal
Per `ADR-0009` (prefer explicit methods/services over magic signals), `User.sync_role_group()` idempotently ensures the `Group` matching `user.role` exists and sets the user's role group membership cleanly, called from `UserFactory` and `accounts/services.py` (and `UserAdmin.save_model`).

### 2. Zero Raw PHI in `RedactionBox`
`RedactionBox` stores `(x, y, width, height)` normalized `[0.0, 1.0]`, `source` (`ocr` | `manual`), and `confidence` (`0.0`–`1.0`). It deliberately omits a `detected_text` column so OCR'd patient names or MRNs never enter PostgreSQL backups or API responses.

### 3. Append-Only `AuditEvent` Guard at Model + QuerySet Level
`AuditEvent` uses a custom `AuditEventQuerySet` whose `.delete()` and `.update()` raise `ValidationError`, plus `AuditEvent.save()` / `AuditEvent.delete()` overrides blocking updates or deletes on persisted rows, and `AuditEventAdmin` disables add/change/delete permissions in `/admin/`.

### 4. TDD Commit Sequence
1. Commit `backend/tests/test_models.py` asserting user/cohort setup, quarantine defaults, coordinate validation, rubric scoring + credentialing eligibility, feedback threading, audit immutability, and admin registration (`test(m1): add failing domain model, rubric, and audit immutability tests`).
2. Implement the 5 apps, migrations, `admin.py`, and `tests/factories.py`, remove `--nomigrations` from `backend/pyproject.toml`, verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m1): implement domain apps, models, migrations, admin, and factories`).
3. Write `learn/01-django-models-orm-admin.md` with exact `file:line` references and commit (`docs(learn): add lesson 01 django models, orm, migrations, and admin`).

## Risks / Trade-offs

- **[Custom `AUTH_USER_MODEL` ordering]** → Setting `AUTH_USER_MODEL = "accounts.User"` in `M1` before any database has been deployed avoids mid-project migration surgery on `django_admin_log` and `auth` foreign keys.
