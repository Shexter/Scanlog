# Tasks: Milestone M6 — Vue 3 Shell, Typed OpenAPI Client, Pinia & Router

## 1. OpenAPI Schema Codegen & TDD Red Phase

- [x] 1.1 Add `openapi-typescript` to `frontend/package.json` + `make schema` in `Makefile`, generate `frontend/src/api/openapi.json` and `frontend/src/api/schema.d.ts`, write `frontend/src/__tests__/auth-and-router.spec.ts` testing CSRF header attachment, Pinia auth store state/actions, and router role guards, confirm `vitest run` fails, and commit (`test(m6): add failing api csrf client, pinia auth, and router guard tests`)

## 2. TDD Green Phase (Typed Client, Pinia Store, Router Guards & Clinical Layout)

- [ ] 2.1 Implement `frontend/src/api/client.ts`, `frontend/src/stores/auth.ts`, `frontend/src/router/index.ts`, `frontend/src/styles/tokens.css`, `frontend/src/components/AppLayout.vue`, route view shells, and updated `App.vue` + `main.ts`, verifying `make test`, `make lint`, `make typecheck`, and `cd frontend && npm run build` exit `0`, then commit (`feat(m6): implement vue shell, openapi client, pinia auth, and role guards`)

## 3. Learning Harness (Lesson 06)

- [ ] 3.1 Write `learn/06-vue-fundamentals-for-react-devs.md` (`.vue` `<script setup>` vs JSX, `ref`/`computed`/`watch` vs hooks, Pinia + `storeToRefs` vs Zustand, `router.beforeEach`, OpenAPI client codegen, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 06 vue sfc, pinia, router, and openapi client`)
