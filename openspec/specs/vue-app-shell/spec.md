# vue-app-shell Specification

## Purpose
Establish the Vue 3 + TypeScript SPA foundation with OpenAPI-generated schema types, CSRF-aware session API calls, Pinia authentication state, and role-enforced client routing.

## Requirements

### Requirement: OpenAPI-typed CSRF-aware API client
The frontend SHALL generate TypeScript schema types from Django's OpenAPI specification and attach `credentials: "include"` plus `X-CSRFToken` headers automatically on state-changing HTTP requests (`POST`, `PUT`, `PATCH`, `DELETE`).

#### Scenario: Unsafe API request attaches CSRF token header
- **WHEN** `apiClient` executes a `POST` request with a `csrftoken` cookie present (or fetched via `/api/auth/csrf/`)
- **THEN** the outgoing `fetch` call MUST include `credentials: "include"` and `X-CSRFToken` matching the token

### Requirement: Pinia authentication store and Vue Router role guards
The SPA MUST guard routes using `router.beforeEach` backed by `useAuthStore`, redirecting unauthenticated users on protected routes to `/login` and redirecting authenticated users lacking the route's required `meta.roles` to `/forbidden`.

#### Scenario: Unauthenticated visitor to `/learner` is redirected to `/login`
- **WHEN** an unauthenticated user navigates to `/learner`
- **THEN** Vue Router MUST redirect navigation to `/login?next=/learner`

#### Scenario: Authenticated Learner navigating to `/director` is redirected to `/forbidden`
- **WHEN** a logged-in user with `role == "learner"` navigates to `/director`
- **THEN** Vue Router MUST block `/director` and redirect to `/forbidden`
