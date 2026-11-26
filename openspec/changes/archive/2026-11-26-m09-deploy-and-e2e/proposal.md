# Proposal: Milestone M9 — Seeded Demo Personas, Playwright E2E, Deploy Configs & README

## Why

To make ScanLog immediately runnable for reviewers and interviewers (`make dev` + `make seed`) and verified end-to-end in a real browser, we need an idempotent `seed_demo` management command creating all three clinical roles, a Playwright Chromium E2E test exercising the full quarantine-to-credentialing lifecycle, production deployment manifests (`render.yaml`, `fly.toml`, `frontend/vercel.json`), and a portfolio-ready `README.md` with a captured demo GIF, architecture diagram, badges, and non-clinical disclaimer.

## What Changes

- Add idempotent `python manage.py seed_demo` (`backend/accounts/management/commands/seed_demo.py`) creating `demo_learner`, `demo_reviewer`, and `demo_director`, cohort `"UBC EM POCUS 2026–2027"`, 4 `ScanType`s with rubrics and illustrative thresholds, 1 confirmed+scored clip, and 1 quarantined synthetic-PHI clip processed through the pipeline; wire `make seed` and auto-seed in `docker-compose.yml`.
- Add Playwright E2E configuration (`frontend/playwright.config.ts`) and browser test (`frontend/e2e/scanlog.spec.ts`) verifying Reviewer redaction confirmation + rubric scoring → Learner credentialing progress update → Program Director audit log verification, and add an `e2e` job to `.github/workflows/ci.yml`.
- Capture an optimized real walkthrough GIF (`docs/assets/scanlog-demo.gif`, `< 900 KB`) from live Playwright Chromium captures.
- Add production deployment blueprints: `render.yaml`, `fly.toml`, and `frontend/vercel.json`.
- Upgrade root `README.md` with problem statement, demo GIF, Mermaid architecture diagram, stack summary, one-command local run, CI/coverage badges, seeded credentials table, and clinical disclaimer.
- Author `learn/09-deploy-and-e2e.md`.

## Non-goals

- Rate limiting, upload magic-byte hardening, and composite caching (`M10`).

## Capabilities

### New Capabilities
- `deploy-and-e2e`: Idempotent demo seeding (`seed_demo`), full-stack Playwright E2E verification, cloud deployment manifests, and portfolio README with live walkthrough GIF.

### Modified Capabilities

## Impact

- `backend/accounts/management/commands/seed_demo.py`, `backend/tests/test_seed_demo.py`
- `frontend/package.json`, `frontend/playwright.config.ts`, `frontend/e2e/scanlog.spec.ts`, `frontend/vercel.json`
- `Makefile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `render.yaml`, `fly.toml`
- `docs/assets/scanlog-demo.gif`, `README.md`
- `learn/09-deploy-and-e2e.md`
