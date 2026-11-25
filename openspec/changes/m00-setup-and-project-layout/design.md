# Design: Milestone M0 — Repo Layout, Tooling & Learning Map

## Context

See `proposal.md` for motivation and `ADR-0001` / `ADR-0009` in `DECISIONS.md`. This change scaffolds the zero-to-green foundation so every subsequent milestone (`M1`–`M11`) inherits working TDD, linting, typechecking, containerization, and CI pipelines.

## Goals / Non-Goals

**Goals:**
- Exact repo-relative structure (`backend/`, `frontend/`, `eval/`, `scripts/`, `learn/`, `.github/workflows/ci.yml`, `docker-compose.yml`, `Makefile`, `.pre-commit-config.yaml`).
- Dual-mode database configuration in `backend/config/settings.py`: uses `DATABASE_URL` (PostgreSQL in Docker Compose and CI) with automatic SQLite fallback for sub-second host `uv run pytest` runs when `DATABASE_URL` is unset (`ADR-0009`).
- Strict TDD commit split even in `M0`: commit failing `backend/tests/test_health.py` and `frontend/src/__tests__/App.spec.ts` **before** implementing `/api/health/` and `App.vue` disclaimer banner.

**Non-Goals:**
- Domain Django apps (`accounts`, `scans`, `reviews`, `credentialing`, `audit`) — deferred to `M1`.
- Real OCR evaluation metrics — `eval/run_eval.py` in `M0` establishes the CLI contract and output path (`eval/results.md`), populated with real Faker + Tesseract metrics in `M5`.

## Decisions

### 1. Repository File Map
- Root:
  - `.gitignore`, `.env.example`, `.pre-commit-config.yaml`, `Makefile`, `docker-compose.yml`, `README.md`, `DATA_SOURCES.md` (placeholder populated from Wayfinder research ticket `01`).
  - `.github/workflows/ci.yml`: parallel `backend` (`uv`, `ruff`, `mypy`, `pytest --cov` with PostgreSQL + Redis service containers) and `frontend` (`npm ci`, `eslint`, `vue-tsc`, `vitest run`, `vite build`) jobs.
- Backend (`backend/`):
  - `pyproject.toml` (Python `>=3.12`, Django 5.1+, `djangorestframework`, `drf-spectacular`, `celery[redis]`, `django-celery-beat`, `psycopg[binary]`, `dj-database-url`, `django-storages[s3]`, `boto3`, `django-cors-headers`, plus dev group `pytest`, `pytest-django`, `pytest-cov`, `factory-boy`, `ruff`, `mypy`, `django-stubs`, `djangorestframework-stubs`), `Dockerfile`, `manage.py`, `config/__init__.py`, `config/settings.py`, `config/celery.py`, `config/urls.py`, `config/views.py`, `config/wsgi.py`, `config/asgi.py`, `tests/test_health.py`.
- Frontend (`frontend/`):
  - `package.json` (Vue 3.5, Vue Router 4, Pinia 2/3, Vite 6, Vitest, `@vue/test-utils`, `jsdom`, `vue-tsc`, TypeScript 5, ESLint 9 flat config), `Dockerfile`, `index.html`, `vite.config.ts` (proxying `/api` and `/admin` to `http://localhost:8000`), `tsconfig.json`, `eslint.config.js`, `src/main.ts`, `src/App.vue`, `src/__tests__/App.spec.ts`.
- Evaluation (`eval/`):
  - `eval/run_eval.py`: runnable via `uv run --project backend python eval/run_eval.py`.
- Learning Harness (`learn/`):
  - `learn/README.md`, `learn/00-setup-and-project-layout.md`.

### 2. TDD Commit Sequence
1. Commit tooling/project manifests + **failing** backend health test (`backend/tests/test_health.py` expecting `200` on `/api/health/` while route is absent) and **failing** frontend smoke test (`frontend/src/__tests__/App.spec.ts` expecting ScanLog title & non-clinical disclaimer while `App.vue` is empty stub).
2. Commit implementation (`backend/config/views.py` + `urls.py` and `frontend/src/App.vue`) turning `make test`, `make lint`, and `make typecheck` green.
3. Commit `learn/README.md` and `learn/00-setup-and-project-layout.md` with verified `file:line` references.

## Risks / Trade-offs

- **[Python 3.14 on host vs Python 3.12 in Docker/CI]** → `uv python install 3.12` (or `>=3.12` compatibility) ensures `mypy`, `django-stubs`, `psycopg[binary]`, and future `pydicom`/scientific wheels install cleanly from prebuilt arm64 wheels without Cython compilation failures on bleeding-edge 3.14. Pinning `.python-version` to `3.12` via `uv` guarantees 1:1 parity between macOS host, Docker (`python:3.12-slim`), and GitHub Actions!
