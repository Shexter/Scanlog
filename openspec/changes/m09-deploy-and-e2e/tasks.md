# Tasks: Milestone M9 — Seeded Demo, Playwright E2E, Deploy Configs & README

## 1. TDD Red Phase (Failing Demo Seeder & E2E Tests)

- [x] 1.1 Write `backend/tests/test_seed_demo.py` asserting idempotent `seed_demo` provisioning and `frontend/e2e/scanlog.spec.ts` defining the multi-role browser journey; confirm `pytest tests/test_seed_demo.py` fails and commit (`test(m9): add failing seed_demo command and playwright e2e role journey tests`)

## 2. TDD Green Phase (Seeder, Playwright E2E, GIF Capture, Deploy Blueprints & README)

- [ ] 2.1 Implement `backend/accounts/management/commands/seed_demo.py`, install `@playwright/test` + Chromium, add `frontend/playwright.config.ts`, `render.yaml`, `fly.toml`, `frontend/vercel.json`, update `Makefile`, `docker-compose.yml`, `.github/workflows/ci.yml`, and `README.md` (with captured `docs/assets/scanlog-demo.gif`), verify `make test`, Playwright E2E, `make lint`, and `make typecheck` all exit `0`, and commit (`feat(m9): add demo seeder, playwright e2e, deploy configs, and readme`)

## 3. Learning Harness (Lesson 09)

- [ ] 3.1 Write `learn/09-deploy-and-e2e.md` (Django custom management commands, Playwright E2E vs Vitest JSDOM, Vercel `/api/*` edge rewrite for `SameSite=Lax` cookies, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 09 playwright e2e and split-origin cookie deployment`)
