# Lesson 06: Vue 3 Fundamentals for React Developers — SFCs, Pinia, Router & OpenAPI Codegen

## 1. Concepts (Bridged from React + Next.js + Zustand)

1. **Single-File Components (`.vue` `<script setup>`) vs React `.tsx`**
   - A `.vue` file splits into `<script setup lang="ts">`, `<template>`, and `<style scoped>`.
   - **Mental Model Shift #1:** In React, your component function runs on **every render**, so hooks rely on call-order arrays and `useMemo(..., [deps])` requires manual dependency lists. In Vue 3, `<script setup>` runs **once on mount**! `ref()` and `computed()` wrap values in ES `Proxy` getters/setters—when `username.value` changes, Vue updates *only* the exact DOM node bound to it without re-running `<script setup>`.
   - **Mental Model Shift #2 (`.value` in TS vs Auto-Unwrapping in `<template>`):** Inside `<script setup>`, read/write `username.value`. Inside `<template>`, write `v-model="username"` or `{{ username }}` (**never** `{{ username.value }}`).
   - **`<style scoped>`:** Compiles component-specific `[data-v-xxxx]` attribute selectors automatically—zero CSS-module `.module.css` import boilerplate!
2. **Pinia (`defineStore`) + `storeToRefs()` vs Zustand**
   - `useAuthStore` (`frontend/src/stores/auth.ts:7-77`) uses Pinia's setup-store syntax: `ref()` = state, `computed()` = getters, functions = actions.
   - **Critical Gotcha:** If you write `const { user, isAuthenticated } = useAuthStore()`, JavaScript copies the current primitive/object value out of the reactive Proxy and **breaks reactivity**! Always wrap state/getters with `storeToRefs(authStore)` (`frontend/src/components/AppLayout.vue:7-8`), while actions (`authStore.logout`) can be called or destructured directly.
3. **End-to-End Schema Safety (`drf-spectacular` → `openapi-typescript`)**
   - Running `make schema` (`Makefile:31-34`) exports `frontend/src/api/openapi.json` directly from Django's serializers and compiles `frontend/src/api/schema.d.ts` in ~30ms. If a Django field name or enum changes, `npm run typecheck` (`vue-tsc`) catches the mismatch at compile time!

---

## 2. Code Tour (`file:line`)

1. `frontend/src/api/schema.d.ts:392-430` — Auto-generated TypeScript union enums (`ActionEnum`, `RoleEnum`, `PipelineStatusEnum`) and response shapes (`Clip`, `UserMe`, `ScanType`) straight from DRF.
2. `frontend/src/api/client.ts:66-109` — `apiRequest()` wraps native `fetch` with `credentials: "include"`, reads `csrftoken` (or calls `/api/auth/csrf/` lazily), attaches `X-CSRFToken` on unsafe HTTP verbs (`lines 73-78`), and refreshes the rotated CSRF cookie right after `login()` (`lines 121-122`).
3. `frontend/src/stores/auth.ts:7-77` — `useAuthStore` manages `user`, `initialized`, `isLearner`/`isReviewer`/`isProgramDirector`, `defaultHomeRoute`, and `bootstrap()`/`login()`/`logout()`.
4. `frontend/src/router/index.ts:68-100` — `createAppRouter()` augments `RouteMeta` (`lines 18-23`) with `public?: boolean` and `roles?: UserRole[]`, then enforces session bootstrap + role checks inside `router.beforeEach` (`lines 74-98`).
5. `frontend/src/main.ts:9-13` — Installs `app.use(pinia)` *before* `app.use(createAppRouter())` so `router.beforeEach` has an active Pinia instance on initial page load.
6. `frontend/src/components/AppLayout.vue:1-74` — Demonstrates `storeToRefs`, `v-if` conditional nav items per role, `<RouterLink>`, and `<slot />` (Vue's equivalent of React `children`).
7. `frontend/src/views/LoginView.vue:35-65` — Demonstrates `@submit.prevent="submitLogin"` (event modifier replacing `e.preventDefault()`) and `v-model="username"` (two-way controlled input binding).

---

## 3. Trace a Navigation: Unauthenticated `/learner` → `/login?next=/learner` → Role Guard

Follow `frontend/src/__tests__/auth-and-router.spec.ts:31-62`:

1. User navigates to `/learner`.
2. `router.beforeEach` (`frontend/src/router/index.ts:74`) sees `!auth.initialized` and awaits `auth.bootstrap()` (`stores/auth.ts:25-36`), which calls `GET /api/auth/me/`.
3. Backend returns `403` → `auth.user = null`, `auth.initialized = true`.
4. `router.beforeEach` (`line 87`) sees `!auth.isAuthenticated` on a non-public route and returns `{ path: "/login", query: { next: "/learner" } }`.
5. After `LoginView` calls `authStore.login(...)` (`views/LoginView.vue:14-16`), `user.value` becomes `role: "learner"`, and `router.push(next)` lands on `/learner`.
6. If that Learner then navigates to `/director`, `router.beforeEach` (`lines 91-94`) checks `to.meta.roles` (`["program_director"]`), sees `"learner"` is excluded, and redirects to `/forbidden`.

---

## 4. Why It's Built This Way

- **Client Role Guards = UX, Backend Permissions = Security**: Hiding `/director` in Vue Router prevents confusing dead-end screens, while Django's `IsProgramDirector` + `ClipObjectPermission` (`M2`) enforce real security even if someone crafts raw `curl` requests.
- **Native `fetch` + `openapi-typescript` over Axios (`ponytail`)**: Saves ~14 kB gzipped and zero runtime library surface while giving full OpenAPI type inference.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Witness broken reactivity without `storeToRefs`
In `frontend/src/components/AppLayout.vue:7`, temporarily replace `storeToRefs(authStore)` with plain `const { isAuthenticated, user } = authStore;` and test logging in after mount. Why doesn't the topbar update?

<details>
<summary>Solution</summary>

Plain destructuring extracts the initial `false` boolean and `null` reference at setup time, severing Vue's `Ref` subscription! `storeToRefs(authStore)` converts every Pinia state property and getter into a linked `Ref` that stays live across mutations.
</details>

### Exercise 2: Compare `@submit.prevent` with React's `onSubmit`
Look at `<form @submit.prevent="submitLogin">` in `LoginView.vue:35`. What DOM call does `.prevent` compile to?

<details>
<summary>Solution</summary>

Vue compiles `@submit.prevent="fn"` into an event handler that calls `event.preventDefault()` before invoking `fn`, keeping `submitLogin()` pure domain logic with zero `FormEvent` boilerplate!
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why must you use `storeToRefs(store)` when destructuring state or getters from a Pinia store, yet NOT for actions?**
<details>
<summary>Answer</summary>

State and getters are reactive properties unwrapped on the store `Proxy`—plain destructuring copies their current snapshot value and loses reactivity. Actions are plain functions bound to the store closure, so destructuring them directly is safe.
</details>

2. **How does `v-model` on a native `<input>` vs a custom Vue child component map to React?**
<details>
<summary>Answer</summary>

On `<input v-model="text" />`, Vue compiles `:value="text"` + `@input="text = $event.target.value"`. On a custom component `<Child v-model="boxes" />`, Vue passes prop `:modelValue="boxes"` and listens for `@update:modelValue="boxes = $event"` (simplified in Vue 3.4+ via `defineModel()`).
</details>

3. **Why does `api.login()` in `frontend/src/api/client.ts:122` immediately call `GET /api/auth/csrf/` after `POST /api/auth/login/` succeeds?**
<details>
<summary>Answer</summary>

Django's `login()` rotates the CSRF secret to prevent pre-login CSRF fixation. Refreshing `/api/auth/csrf/` ensures subsequent `POST`/`PUT` mutations (`uploadClip`, `logout`, `confirmRedaction`) send the post-login token rather than failing with `403`.
</details>

4. **Why must `app.use(pinia)` be called before `app.use(router)` in `main.ts`?**
<details>
<summary>Answer</summary>

Installing the router triggers initial route resolution, which fires `router.beforeEach()` (`router/index.ts:74`), calling `useAuthStore()`. Calling `useAuthStore()` before an active Pinia instance is registered throws a runtime Pinia initialization error.
</details>

5. **What happens if you place `v-if` and `v-for` on the exact same HTML element in Vue 3?**
<details>
<summary>Answer</summary>

In Vue 3, `v-if` has **higher precedence** than `v-for`! That means `v-if` evaluates *before* the loop variable exists (throwing a ReferenceError if `v-if` references the loop item). Instead, filter via a `computed()` array or put `v-for` on a `<template>` wrapper outside `v-if`.
</details>
