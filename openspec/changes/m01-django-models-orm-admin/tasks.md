# Tasks: Milestone M1 — Django Domain Apps, ORM Models, Admin & Factories

## 1. TDD Red Phase (Failing Model & Invariant Tests)

- [x] 1.1 Write `backend/tests/test_models.py` covering `User`/`Cohort` role-group sync, `Clip` quarantine defaults, `RedactionBox` `[0, 1]` bounds validation, `Rubric` + `Review` passing evaluation & `counts_toward_credentialing`, `FeedbackNote` reply threading, `AuditEvent` append-only immutability, and Django Admin registrations; confirm `pytest` fails as expected and commit (`test(m1): add failing domain model, rubric, and audit immutability tests`)

## 2. TDD Green Phase (Apps, Models, Migrations, Admin & Factories)

- [x] 2.1 Implement `accounts`, `credentialing`, `scans`, `reviews`, and `audit` (`apps.py`, `models.py`, `admin.py`), register them in `backend/config/settings.py` (`AUTH_USER_MODEL = "accounts.User"`), and generate `0001_initial.py` migrations via `manage.py makemigrations`
- [x] 2.2 Implement `backend/tests/factories.py` (`factory_boy`), enable migrations in `backend/pyproject.toml`, verify `make test`, `make lint`, and `make typecheck` exit `0`, and commit (`feat(m1): implement domain apps, models, migrations, admin, and factories`)

## 3. Learning Harness (Lesson 01)

- [ ] 3.1 Write `learn/01-django-models-orm-admin.md` (concepts bridged from SQLAlchemy/Alembic, verified `file:line` tour, traced ORM evaluation flow, trade-offs, 3 `<details>` exercises, 5 `<details>` quiz questions) and commit (`docs(learn): add lesson 01 django models, orm, migrations, and admin`)
