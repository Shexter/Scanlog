# Proposal: Milestone M0 — Repo Layout, Docker Compose, CI, Tooling & Learning Map

## Why

Before building ScanLog's domain models (`M1`), permissions (`M2`), or redaction pipeline (`M4`–`M5`), we need a reproducible monorepo skeleton (`ADR-0001`, `ADR-0009`) where `make dev`, `make test`, `make eval`, linters, typecheckers, and GitHub Actions CI run deterministically—paired with the entry study guide (`learn/README.md` and `learn/00-setup-and-project-layout.md`).

## What Changes

- Initialize the monorepo layout (`backend/`, `frontend/`, `eval/`, `scripts/`, `learn/`) per `ADR-0001`.
- Bootstrap minimal Django 5 + DRF skeleton in `backend/` managed with `uv` (`pyproject.toml`), `pytest-django`, `ruff`, `mypy` (`django-stubs`), and a `/api/health/` readiness endpoint developed test-first (`ADR-0009`).
- Bootstrap minimal Vue 3 + TypeScript + Vite skeleton in `frontend/` (`package.json`, `vite.config.ts`, `vitest`, `eslint`, `vue-tsc`) with a minimal root `<App />` smoke test.
- Create `eval/` runner stub (`eval/run_eval.py`) so `make eval` executes cleanly as a CLI skeleton ready for `M5`.
- Add `docker-compose.yml` defining `db` (PostgreSQL 16), `redis` (Redis 7), `minio` (MinIO + bucket init), `backend` (Django), `celery_worker`, `celery_beat`, and `frontend` (Vite dev server with `/api` proxy).
- Add root `Makefile` (`make dev`, `make test`, `make eval`, `make lint`, `make typecheck`), `.pre-commit-config.yaml`, `.gitignore`, `.env.example`, and `.github/workflows/ci.yml`.
- Author root `README.md` (with mandatory clinical disclaimer), `learn/README.md` (study order, end-to-end Mermaid request-flow diagram, Django↔FastAPI and Vue↔React cheat sheets), and `learn/00-setup-and-project-layout.md`.

## Non-goals

- Domain apps (`accounts`, `scans`, `reviews`, `credentialing`, `audit`) and database models (`M1`).
- Authentication, groups, or object-level permissions (`M2`).
- S3 upload presigning, `pydicom` scrubbing, or Celery OCR task chains (`M4`–`M5`).

## Capabilities

### New Capabilities
- `platform-foundation`: Monorepo structure, `/api/health/` liveness endpoint, developer `Makefile` workflow (`dev`/`test`/`eval`), Docker Compose multi-service orchestration, CI quality gates, and learning harness map (`learn/README.md`).

### Modified Capabilities

## Impact

- Root tooling: `Makefile`, `docker-compose.yml`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.env.example`, `.gitignore`, `README.md`.
- Backend (`backend/`): `pyproject.toml`, `manage.py`, `config/{settings,urls,wsgi,asgi}.py`, `tests/test_health.py`.
- Frontend (`frontend/`): `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `src/{main.ts,App.vue}`, `src/__tests__/App.spec.ts`.
- Evaluation (`eval/`): `run_eval.py`.
- Learning harness (`learn/`): `learn/README.md`, `learn/00-setup-and-project-layout.md`.
