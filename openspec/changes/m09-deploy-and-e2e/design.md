# Design: Milestone M9 — Seeded Demo, Playwright E2E, Deploy Configs & README

## Context

See `proposal.md` and `ADR-0001` / `ADR-0002` / `ADR-0009`.

## Goals / Non-Goals

**Goals:**
- One-command `make seed` + automatic seeding in `docker-compose.yml` so `make dev` boots with `demo_learner`, `demo_reviewer`, and `demo_director` ready to click on `LoginView.vue`.
- Real Chromium Playwright E2E running both locally (`make test-e2e`) and in GitHub Actions CI.
- Real < 900 KB GIF (`docs/assets/scanlog-demo.gif`) stitched via `ffmpeg` palettegen from actual Playwright viewport frames so `README.md` showcases the real dark-slate UI.

**Non-Goals:**
- Connecting paid live cloud credentials during automated CI.

## Decisions

### 1. Split Deployment Cookie Strategy (`frontend/vercel.json` + `render.yaml` / `fly.toml`)
When deploying the Vue static build on Vercel/Netlify and Django on Render/Fly.io, `frontend/vercel.json` rewrites `/api/:path*` to the backend origin! Just like Vite's dev proxy, edge-rewriting `/api/*` keeps browser requests **first-party same-origin**, preserving `SameSite=Lax` `HttpOnly` session cookies even across split cloud hosts without third-party cookie deprecation issues!

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_seed_demo.py` and `frontend/e2e/scanlog.spec.ts` (`test(m9): add failing seed_demo command and playwright e2e role journey tests`).
2. Implement `seed_demo.py`, `playwright.config.ts`, `render.yaml`, `fly.toml`, `frontend/vercel.json`, update `.github/workflows/ci.yml` + `Makefile` + `docker-compose.yml`, run Playwright E2E + capture `docs/assets/scanlog-demo.gif`, update `README.md`, verify all checks pass, and commit (`feat(m9): add demo seeder, playwright e2e, deploy configs, and readme`).
3. Write `learn/09-deploy-and-e2e.md` and commit (`docs(learn): add lesson 09 playwright e2e and split-origin cookie deployment`).

## Risks / Trade-offs

- **[GIF size vs pre-commit 1024 KB cap]** → Rendering 6–8 key walkthrough frames at `960x600` through `ffmpeg` two-pass `palettegen`/`paletteuse` produces a crisp ~180–400 KB GIF well below `.pre-commit-config.yaml`'s `maxkb=1024` limit.
