# Tasks: Milestone M0 — Repo Layout, Tooling & Learning Map

## 1. Monorepo Tooling & Service Manifests

- [x] 1.1 Create `.gitignore`, `.env.example`, `.pre-commit-config.yaml`, `Makefile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `README.md` (with clinical disclaimer), and `eval/run_eval.py`, verifying `docker compose config` and `make eval` exit `0`
- [x] 1.2 Initialize `backend/` (`pyproject.toml`, `.python-version`, `Dockerfile`, `manage.py`, `config/` skeleton without `/api/health/` route yet) via `uv` and verify `uv sync` succeeds
- [x] 1.3 Initialize `frontend/` (`package.json`, `Dockerfile`, `vite.config.ts`, `tsconfig.json`, `eslint.config.js`, `index.html`, minimal `src/main.ts` and stub `src/App.vue`) and verify `npm install` succeeds

## 2. TDD Red Phase (Failing Tests Committed First)

- [x] 2.1 Write `backend/tests/test_health.py` asserting `GET /api/health/` returns `200` + `{"status": "ok", "service": "scanlog-api"}` and `frontend/src/__tests__/App.spec.ts` asserting the ScanLog header and non-clinical disclaimer render; confirm both fail as expected, then commit (`test(m0): add failing backend health and frontend shell smoke tests`)

## 3. TDD Green Phase & Quality Gates

- [x] 3.1 Implement `/api/health/` in `backend/config/views.py` + `backend/config/urls.py` and the root shell + disclaimer footer in `frontend/src/App.vue`, verifying `make test`, `make lint`, and `make typecheck` all exit `0`, then commit (`feat(m0): implement health check, vue shell, and repo infrastructure`)

## 4. Learning Harness (`learn/README.md` & Lesson 00)

- [ ] 4.1 Write `learn/README.md` (recommended study order, Mermaid end-to-end architecture diagram, Django↔FastAPI and Vue↔React cheat sheets) and `learn/00-setup-and-project-layout.md` (concepts, verified `file:line` code tour, traced `/api/health/` request, trade-offs, 3 `<details>` exercises, 5 `<details>` quiz questions), then commit (`docs(learn): add study map and lesson 00 setup guide`)
