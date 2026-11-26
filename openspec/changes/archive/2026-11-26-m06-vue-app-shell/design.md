# Design: Milestone M6 — Vue 3 Shell, Typed OpenAPI Client, Pinia & Router

## Context

See `proposal.md`, `ADR-0001`, `ADR-0002`, and `impeccable` Operate mode guidelines.

## Goals / Non-Goals

**Goals:**
- Genuine schema-driven TypeScript types (`openapi-typescript` reading `src/api/openapi.json` exported from `manage.py spectacular`).
- Native `fetch` client (`ponytail`: zero Axios dependency) handling `csrftoken` cookie + `/api/auth/csrf/` fallback + post-login CSRF refresh.
- Restrained clinical PACS/ultrasound dark-slate Operate design system (`tokens.css`: fixed `rem` type scale, ≥4.5:1 tinted slate contrast, tabular numerals, focus rings, authored SVG icons, zero eyebrows/gradient-text/emoji).

**Non-Goals:**
- Canvas scrubber (`M7`) and full CRUD forms (`M8`).

## Decisions

### 1. Pinia Setup Store Pattern
Use Pinia's Composition API syntax (`defineStore("auth", () => { ... })`), which maps 1-to-1 with Vue `<script setup>`: `ref()`s become state, `computed()`s become getters, and functions become actions.

### 2. TDD Commit Sequence
1. Install `openapi-typescript`, export `openapi.json` + `schema.d.ts`, and commit `frontend/src/__tests__/auth-and-router.spec.ts` asserting CSRF header injection, Pinia `login`/`logout`, unauthenticated `/login` redirect, and Learner `/director` → `/forbidden` redirect (`test(m6): add failing api csrf client, pinia auth, and router guard tests`).
2. Implement `src/api/client.ts`, `src/stores/auth.ts`, `src/router/index.ts`, `src/styles/tokens.css`, `src/components/AppLayout.vue`, view shells, and `App.vue`/`main.ts`; verify `make test`, `make lint`, `make typecheck`, and `npm run build` pass, and commit (`feat(m6): implement vue shell, openapi client, pinia auth, and role guards`).
3. Write `learn/06-vue-fundamentals-for-react-devs.md` and commit (`docs(learn): add lesson 06 vue sfc, pinia, router, and openapi client`).

## Risks / Trade-offs

- **[Pinia reactivity destructuring]** → Document `storeToRefs(authStore)` clearly so components never lose reactivity by plain object destructuring.
