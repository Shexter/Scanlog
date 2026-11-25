# Lesson 00: Monorepo Layout, Django Bootstrap, Vite Proxy & TDD Workflow

## 1. Concepts (Bridged from FastAPI & React)

If you have built backends in **FastAPI** and SPAs in **React / Next.js**, three architectural differences stand out the moment you open a **Django + Vue** repository:

1. **Global Settings Module (`DJANGO_SETTINGS_MODULE`) vs Explicit `FastAPI()` Instance**
   - In FastAPI, you instantiate `app = FastAPI()` inside `main.py` and import `Settings()` from `pydantic-settings` wherever needed.
   - In Django, configuration lives in `backend/config/settings.py` and is bound globally via `os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")` inside `manage.py`, `wsgi.py`, `asgi.py`, `celery.py`, and `pyproject.toml` (`[tool.pytest.ini_options]`). Every installed plugin—ORM, middleware, DRF, Celery—reads `django.conf.settings` from that central registry.
2. **`MIDDLEWARE` Onion Order Matters (Especially for Session + CSRF Auth)**
   - Just like Starlette middleware wraps an ASGI app, Django's `MIDDLEWARE` list executes top-to-bottom on the request and bottom-to-top on the response.
   - `SessionMiddleware` **must** precede `CsrfViewMiddleware` and `AuthenticationMiddleware` (`backend/config/settings.py:51-54`) so `request.session` exists before `request.user` is resolved.
3. **Vite Dev Proxy = Same-Origin Cookie Semantics**
   - Because ScanLog uses `HttpOnly`, `SameSite=Lax` session cookies (`ADR-0002`), proxying `/api` and `/admin` inside `frontend/vite.config.ts:15-24` makes the browser talk to `http://localhost:5173/api/...` as a **same-origin** request—avoiding cross-site `SameSite=None; Secure` headaches during local development.

---

## 2. Code Tour (`file:line`)

Read these files in order:

1. `Makefile:1-25` — Notice how `make dev`, `make test`, `make eval`, `make lint`, and `make typecheck` give you identical entrypoints locally and in CI.
2. `docker-compose.yml:1-130` — Seven orchestrated containers (`db`, `redis`, `minio`, `minio_init`, `backend`, `celery_worker`, `celery_beat`, `frontend`). Notice `minio_init` (`docker-compose.yml:36-50`) runs `mc anonymous set none` so S3 objects are private by default (`ADR-0006`).
3. `backend/pyproject.toml:34-55` — Configures `pytest-django` (`DJANGO_SETTINGS_MODULE = "config.settings"`), `ruff`, and `mypy` with `mypy_django_plugin` + `mypy_drf_plugin` so Django QuerySets and DRF Serializers are statically type-checked.
4. `backend/config/settings.py:31-57` — `INSTALLED_APPS` registers modular slices; `MIDDLEWARE` wires WhiteNoise, CORS, sessions, CSRF, and authentication in exact order.
5. `backend/config/settings.py:81-86` — `dj_database_url.config(...)` connects to PostgreSQL when `DATABASE_URL` is set (Docker & CI) and falls back to SQLite for sub-100ms host `uv run pytest` loops (`ADR-0009`).
6. `backend/config/settings.py:155-170` — `REST_FRAMEWORK` sets **secure-by-default** posture: every DRF endpoint requires `SessionAuthentication` + `IsAuthenticated` unless explicitly opted out (like `health_check`).
7. `backend/config/celery.py:10-16` — Bootstraps the Celery worker app, reads `CELERY_*` keys from `settings.py`, and calls `autodiscover_tasks()`.
8. `backend/config/views.py:13-29` & `backend/config/urls.py:11-16` — Function-based DRF view `@api_view(["GET"])` decorated with `@permission_classes([AllowAny])` and `@extend_schema(...)` so `/api/docs/` documents `/api/health/`.
9. `frontend/vite.config.ts:14-29` — Proxies `/api` to Django (`:8000`) and configures Vitest with `jsdom`.
10. `frontend/src/main.ts:1-9` & `frontend/src/App.vue:1-21` — Your first Vue 3 Single-File Component (`.vue`): `<script setup lang="ts">` declares reactive bindings exposed directly to `<template>` without a `return` statement.

---

## 3. Trace a Request: `GET /api/health/`

Follow what happens when `backend/tests/test_health.py:8` executes `client.get("/api/health/")`:

1. **Test Client (`tests/test_health.py:9`)**: Django's test `Client` constructs a synthetic WSGI `GET /api/health/` request without opening a TCP socket.
2. **Middleware Stack (`config/settings.py:47-57`)**: The request passes through `SecurityMiddleware` → `WhiteNoiseMiddleware` → `CorsMiddleware` → `SessionMiddleware` → `CommonMiddleware` → `CsrfViewMiddleware` (`GET` is a safe method, so no CSRF token required) → `AuthenticationMiddleware` (attaches `AnonymousUser` to `request.user`).
3. **URL Resolver (`config/urls.py:13`)**: Django matches `"api/health/"` against `urlpatterns` and dispatches to `health_check`.
4. **DRF Wrapper (`config/views.py:24-29`)**: `@api_view(["GET"])` upgrades Django's `HttpRequest` into a DRF `Request`, runs `permission_classes` (`AllowAny` overrides the global `IsAuthenticated` default in `settings.py:160`), executes `health_check`, and serializes the Python `dict` into a JSON `Response` (`200 OK`).
5. **Assertion (`tests/test_health.py:10-11`)**: `pytest` verifies `status_code == 200` and `response.json() == {"status": "ok", "service": "scanlog-api"}` in ~90ms.

---

## 4. Why It's Built This Way

- **Default-deny API permissions (`IsAuthenticated` in `REST_FRAMEWORK`)**: In FastAPI, forgetting `Depends(get_current_user)` on one route silently exposes that endpoint publicly. Setting `DEFAULT_PERMISSION_CLASSES = ["IsAuthenticated"]` in `settings.py:159-161` flips the failure mode: forgetting a permission class fails **closed** (`403`), and public endpoints must explicitly declare `@permission_classes([AllowAny])`.
- **Red → Green Git Commits**: Run `git log --oneline -n 3` right now—you'll see `test(m0): ...` committed *before* `feat(m0): ...`. Every milestone in ScanLog preserves this pairing so you can `git show` any test commit and watch how tests drove the API contract.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Add an API version field to `/api/health/`
Add `"version": "0.1.0"` to the health response following TDD (update `backend/tests/test_health.py` first, watch `make test-backend` fail, then update `backend/config/views.py` including its `@extend_schema` serializer).

<details>
<summary>Solution</summary>

1. In `backend/tests/test_health.py`, update the assertion:
   ```python
   assert response.json() == {"status": "ok", "service": "scanlog-api", "version": "0.1.0"}
   ```
2. Run `make test-backend` to observe the red failure.
3. In `backend/config/views.py`, add `"version": serializers.CharField()` to `inline_serializer` and `"version": "0.1.0"` to the returned dict. Run `make test-backend` + `make typecheck` to confirm green (revert afterwards to keep `main` clean).
</details>

### Exercise 2: Prove default-deny permissions work
Temporarily comment out `@permission_classes([AllowAny])` in `backend/config/views.py:25` and run `make test-backend`. What status code does DRF return, and why `403` instead of `401`?

<details>
<summary>Solution</summary>

`pytest` fails with `assert 403 == 200`! Under DRF's `SessionAuthentication`, unauthenticated requests receive `403 Forbidden` (rather than `401 Unauthorized`, which HTTP reserves for schemes sending a `WWW-Authenticate` challenge header like `Bearer` or `Basic`).
</details>

### Exercise 3: Render a reactive counter inside `App.vue`
In `frontend/src/App.vue`, import `ref` from `"vue"`, create `const clicks = ref(0)`, and add `<button @click="clicks++">Clicked {{ clicks }}</button>`. Write a 4-line Vitest test triggering `await wrapper.find("button").trigger("click")`.

<details>
<summary>Solution</summary>

Notice two Vue-specific rules compared to React:
1. Inside `<template>`, Vue automatically unwraps `clicks` (`{{ clicks }}`), whereas in `<script setup>` TypeScript code you mutate `clicks.value++`.
2. In `@vue/test-utils`, DOM updates after state mutations are batched on Vue's microtask queue—always `await wrapper.find("button").trigger("click")` so Vue flushes the DOM before `expect(wrapper.text())` runs!
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **In FastAPI, forgetting an auth dependency leaves an endpoint public. How does ScanLog's DRF setup prevent accidental unauthenticated endpoints?**
<details>
<summary>Answer</summary>

`REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]` in `backend/config/settings.py:159-161` is set globally to `IsAuthenticated`. Every DRF view inherits that requirement automatically unless a developer deliberately opts out with `permission_classes = [AllowAny]`.
</details>

2. **Why does `SessionMiddleware` appear above `AuthenticationMiddleware` and `CsrfViewMiddleware` in `MIDDLEWARE`?**
<details>
<summary>Answer</summary>

Django processes request middleware top-to-bottom. `AuthenticationMiddleware` reads the logged-in user's ID from `request.session` (`_auth_user_id`), which is populated by `SessionMiddleware` from the `sessionid` cookie. Reversing them raises an `ImproperlyConfigured` / `AttributeError` because `request.session` wouldn't exist yet.
</details>

3. **Why does `frontend/vite.config.ts` proxy `/api` to `http://localhost:8000` instead of having Vue call `http://localhost:8000/api` directly in local dev?**
<details>
<summary>Answer</summary>

Proxying `/api` through Vite (`localhost:5173/api -> localhost:8000/api`) keeps browser requests same-origin (`localhost:5173`), allowing `SameSite=Lax` + `HttpOnly` session cookies and `csrftoken` cookies to work identically to a reverse-proxied production deployment without weakening cookie security to `SameSite=None`.
</details>

4. **How does `minio_init` in `docker-compose.yml` protect uploaded ultrasound clips if someone guesses an S3 object key?**
<details>
<summary>Answer</summary>

`minio_init` executes `mc anonymous set none local/scanlog-clips` (`docker-compose.yml:44`), disabling unauthenticated bucket reads. Even if an attacker guesses a key path, MinIO/S3 rejects unsigned GET requests with `403 AccessDenied`; clients can only read objects via time-limited S3v4 presigned URLs issued after Django verifies object-level permissions (`ADR-0006`).
</details>

5. **In Vue 3 `<script setup>`, how many times does the top-level script body execute over a component's lifetime compared to a React function component?**
<details>
<summary>Answer</summary>

Exactly **once** per component instance mount! In React, the component function re-executes on every state update; in Vue 3, `setup()` runs once to wire reactive `Proxy` dependencies, and only the specific compiled template expressions or `computed`/`watch` callbacks subscribed to a mutated `ref` re-run.
</details>
