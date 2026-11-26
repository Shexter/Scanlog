# Proposal: Milestone M6 — Vue 3 App Shell, Generated OpenAPI Client, Pinia Auth & Role Guards

## Why

Before building ScanLog's interactive canvas clip viewer (`M7`) and end-to-end feature screens (`M8`), the Vue 3 + TypeScript SPA needs a strongly typed API client generated from Django's OpenAPI schema (`ADR-0001`), a reactive Pinia session+CSRF auth store (`ADR-0002`), role-gated Vue Router navigation, and a clinical-grade Operate shell layout.

## What Changes

- Export OpenAPI 3.0 schema from `drf-spectacular` into `frontend/src/api/openapi.json` and generate TypeScript definitions (`frontend/src/api/schema.d.ts`) via `openapi-typescript` (`make schema`).
- Implement `frontend/src/api/client.ts` wrapping native `fetch` with `credentials: "include"`, automatic `csrftoken` cookie reading / lazy `GET /api/auth/csrf/` bootstrap, and post-login CSRF rotation handling.
- Implement Pinia `useAuthStore` (`frontend/src/stores/auth.ts`) with `user`, role computed getters (`isLearner`, `isReviewer`, `isProgramDirector`), `bootstrap()`, `login()`, and `logout()`.
- Implement Vue Router (`frontend/src/router/index.ts`) with `router.beforeEach` enforcing authentication and per-route `meta.roles` authorization (`/login`, `/learner`, `/reviewer`, `/director`, `/clips/:id`, `/forbidden`).
- Build the clinical Operate shell (`frontend/src/styles/tokens.css`, `frontend/src/components/AppLayout.vue`, `frontend/src/views/{LoginView,ForbiddenView,LearnerDashboardView,ReviewerQueueView,DirectorConsoleView,ClipDetailView}.vue`, and updated `App.vue` + `main.ts`).
- Write Vitest suite (`frontend/src/__tests__/auth-and-router.spec.ts`) testing CSRF client injection, Pinia auth transitions, and router role guards.
- Author `learn/06-vue-fundamentals-for-react-devs.md`.

## Non-goals

- Interactive HTML5 `<video>` + `<canvas>` redaction box drawing/moving/deleting and scrubber markers (`M7`).
- Full rubric scoring forms, progress dashboards, PDF export, and audit search tables (`M8` populates the view shells created in `M6`).

## Capabilities

### New Capabilities
- `vue-app-shell`: OpenAPI-typed client with Session+CSRF handling, Pinia authentication store, role-guarded Vue Router navigation, and clinical workspace layout.

### Modified Capabilities

## Impact

- `Makefile` (`make schema` target)
- `frontend/package.json` (`openapi-typescript` devDependency + `generate:api` script)
- `frontend/src/api/{openapi.json,schema.d.ts,client.ts}`
- `frontend/src/stores/auth.ts`
- `frontend/src/router/index.ts`
- `frontend/src/styles/tokens.css`, `frontend/src/components/AppLayout.vue`, `frontend/src/views/*.vue`, `frontend/src/{App.vue,main.ts}`
- `frontend/src/__tests__/{App.spec.ts,auth-and-router.spec.ts}`
- `learn/06-vue-fundamentals-for-react-devs.md`
