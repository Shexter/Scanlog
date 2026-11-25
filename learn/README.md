# ScanLog Learning Harness (`learn/`)

Welcome to **ScanLog**'s built-in textbook. Every file in this folder was written immediately after its milestone shipped so that line references, tests, and architecture explanations match the real codebase 1-for-1.

Since you already know **React / Next.js / TypeScript** on the frontend and **Python / FastAPI / PostgreSQL / Redis / Docker** on the backend, every lesson bridges new **Django 5**, **Django REST Framework (DRF)**, **Celery**, and **Vue 3 (`<script setup>` + Pinia)** idioms directly to the mental models you already own.

---

## 1. Recommended Study Order

Work through these in order. Do the **Try it** exercises and the **5-question Quiz** at the bottom of each lesson before moving to the next:

| Order | Lesson | What You Master |
|---|---|---|
| 0 | [`00-setup-and-project-layout.md`](./00-setup-and-project-layout.md) | Django `manage.py` + `settings.py` vs FastAPI `app = FastAPI()`, Vite proxy + CSRF alignment, TDD red→green workflow |
| 1 | [`01-django-models-orm-admin.md`](./01-django-models-orm-admin.md) | Django apps, `models.Model` + migrations vs SQLAlchemy/Alembic, Django Admin, `factory_boy` |
| 2 | [`02-auth-and-permissions.md`](./02-auth-and-permissions.md) | `SessionAuthentication` + HttpOnly cookies + CSRF, Django `Group` roles, DRF permission classes & IDOR prevention |
| 3 | [`03-drf-api.md`](./03-drf-api.md) | Serializers vs Pydantic, `ModelViewSet` + Routers, `django-filter`, `select_related`/`prefetch_related` & N+1 tests |
| 4 | [`04-celery-and-file-pipelines.md`](./04-celery-and-file-pipelines.md) | S3/MinIO presigned URLs, `pydicom` PS3.15 tag scrubbing, Celery `chain()` + Celery Beat retention jobs |
| 5 | [`05-ocr-redaction-and-evaluation.md`](./05-ocr-redaction-and-evaluation.md) | Static-overlay keyframe OCR, `ffmpeg` frame redaction, Faker synthetic PHI evaluation (`eval/results.md`) |
| 6 | [`06-vue-fundamentals-for-react-devs.md`](./06-vue-fundamentals-for-react-devs.md) | Single-File Components (`.vue`), `ref`/`computed`/`watch`, Pinia auth store, Vue Router role guards, OpenAPI client |
| 7 | [`07-vue-components-canvas-and-testing.md`](./07-vue-components-canvas-and-testing.md) | Custom HTML5 `<video>` + `<canvas>` redaction box editor, frame scrubber, timestamped markers, Vitest + Vue Test Utils |
| 8 | [`08-feature-flows-end-to-end.md`](./08-feature-flows-end-to-end.md) | Reviewer queue, rubric scoring, threaded timestamped feedback, credentialing dashboard, PDF export, audit log search |
| 9 | [`09-deploy-and-e2e.md`](./09-deploy-and-e2e.md) | Playwright E2E role journeys, seeded demo personas, Render/Fly + Vercel production topology |
| 10 | [`10-security-and-performance.md`](./10-security-and-performance.md) | DRF throttling, upload magic-byte/size validation, security headers, composite DB indexes, accessibility |
| 11 | [`break-it/README.md`](./break-it/README.md) & [`interview.md`](./interview.md) | 6 realistic bug-hunt git branches (`break-it/*`), 15 high-probability interview questions, 60s pitch & 3m walkthrough |

Also read alongside the lessons:
- [`../CONTEXT.md`](../CONTEXT.md) — Canonical domain terms (`Clip`, `ScanType`, `Quarantine`, `Rubric`, `AuditEvent`).
- [`../DECISIONS.md`](../DECISIONS.md) — 10 Architecture Decision Records (`ADR-0001` … `ADR-0010`) explaining *why* alternatives were rejected.

---

## 2. End-to-End Request & Pipeline Architecture

How one clip upload + review request travels through every layer of ScanLog:

```mermaid
flowchart TB
    subgraph Browser["Browser (Vue 3 + TypeScript SPA)"]
        VC["Vue Component (.vue <script setup>)"]
        PS["Pinia Store (useAuthStore / useClipsStore)"]
        AC["Typed OpenAPI Client (fetch + X-CSRFToken + credentials: include)"]
        VC --> PS --> AC
    end

    subgraph API["Django 5 + Django REST Framework"]
        MW["Middleware (SessionMiddleware -> CsrfViewMiddleware -> AuthMiddleware)"]
        VS["DRF ViewSet + Permission Classes (has_permission & has_object_permission)"]
        SR["DRF Serializer (validation + nested representation)"]
        SV["Explicit Service Layer (services.py: assign reviewer, log AuditEvent, enqueue chain)"]
        ORM["Django ORM QuerySet (select_related / prefetch_related)"]
        MW --> VS --> SR --> SV --> ORM
    end

    subgraph Data["Stateful Backing Services"]
        PG[("PostgreSQL 16\n(Clips, Reviews, Rubrics, AuditEvents)")]
        RD[("Redis 7\n(Celery Broker & Result Backend)")]
        S3[("MinIO / S3 Bucket\nquarantine/raw/ & clean/redacted/")]
    end

    subgraph Async["Celery Worker + Celery Beat"]
        CH["Celery Task Chain:\n1. extract_frames\n2. scrub_dicom_tags\n3. detect_burned_in_text\n4. apply_redaction\n5. await_human_confirmation"]
        BT["Celery Beat Periodic Sweep:\npurge_confirmed_raw_media"]
    end

    AC -- "HTTPS / Vite /api Proxy\n(Cookie: sessionid, X-CSRFToken)" --> MW
    ORM <--> PG
    SV -- "Presigned PUT/GET URLs (boto3)" --> S3
    SV -- "chain(...).delay(clip_id)" --> RD
    RD --> CH
    RD --> BT
    CH <--> S3
    CH --> PG
    BT --> S3
```

---

## 3. Framework Bridge Cheat Sheets

### Backend: Django 5 + DRF ↔ FastAPI + SQLAlchemy + Pydantic

| Concept | Django 5 / DRF | FastAPI Equivalent | Key Gotcha for FastAPI Devs |
|---|---|---|---|
| App entry & config | `manage.py` + `config/settings.py` + `WSGI/ASGI` | `app = FastAPI()` + `pydantic-settings` | Django loads `DJANGO_SETTINGS_MODULE` globally at startup before importing models. |
| Modular vertical slice | Django **App** (`INSTALLED_APPS`: models, views, urls, admin, migrations) | Folder with `APIRouter` + SQLAlchemy models | Every model belongs to an installed app; cross-app FKs use `"app_label.ModelName"` strings. |
| Schema & validation | `rest_framework.serializers.Serializer` / `ModelSerializer` | `pydantic.BaseModel` | DRF serializers validate (`is_valid(raise_exception=True)`) **and** save (`serializer.save()`), combining input + output schemas unless split into Read/Write serializers. |
| Routing & controllers | `ModelViewSet` + `DefaultRouter` (`urls.py`) | `@router.get` / `@router.post` functions | One `ModelViewSet` generates `list`, `create`, `retrieve`, `update`, `partial_update`, and `destroy`; add custom endpoints via `@action(detail=True, methods=["post"])`. |
| Auth & permissions | `authentication_classes` + `BasePermission` (`has_permission`, `has_object_permission`) | `Depends(get_current_user)` | **Critical:** DRF's `has_object_permission` ONLY runs when `self.get_object()` is called! Custom `@action` methods must use `self.get_object()`, and `list` must filter in `get_queryset()`. |
| ORM queries | `Clip.objects.select_related("learner").prefetch_related("redaction_boxes").filter(...)` | `select(Clip).options(joinedload(...), selectinload(...)).where(...)` | Django QuerySets are **lazy** and synchronous by default; accessing an un-fetched FK attribute inside a serializer loop silently triggers an **N+1 query**! |
| Schema migrations | `python manage.py makemigrations && python manage.py migrate` | `alembic revision --autogenerate && alembic upgrade head` | Django computes migrations deterministically from `models.py` without needing a live DB connection during `makemigrations`. |
| Background jobs | `Celery` (`@shared_task`, `chain(...)`) + `Redis` + `Celery Beat` | `BackgroundTasks` / `ARQ` / `Celery` | Pass **primitive IDs** (`str(clip.id)`), never ORM model instances, into `.delay()` so tasks serialize cleanly as JSON and read fresh DB state. |
| Built-in backoffice | `django.contrib.admin` (`admin.py`) | None built-in (`sqladmin` third-party) | Zero-frontend ops dashboard out of the box at `/admin/`. |
| Testing | `pytest-django` (`@pytest.mark.django_db`, `APIClient`, `django_assert_num_queries`) | `pytest` + `httpx.AsyncClient` | Tests roll back each test function inside a database transaction automatically. |

---

### Frontend: Vue 3 (`<script setup>` + Pinia) ↔ React 18/19 + Zustand

| Concept | Vue 3 (`<script setup lang="ts">`) | React + TypeScript Equivalent | Key Gotcha for React Devs |
|---|---|---|---|
| Component file | Single-File Component (`.vue`): `<script setup>`, `<template>`, `<style scoped>` | `.tsx` function returning JSX + CSS modules/Tailwind | `<script setup>` runs **once per component mount**, NOT on every re-render! Never put render-time imperative resets at the top level expecting them to re-run on state change. |
| Local primitive state | `const count = ref(0)` (`count.value++` in TS, `{{ count }}` in `<template>`) | `const [count, setCount] = useState(0)` | In `<script setup>`, read/mutate `.value`; inside `<template>`, Vue auto-unwraps `ref`s so writing `{{ count.value }}` is wrong! |
| Object reactive state | `ref({...})` or `reactive({...})` | `useState({...})` | Vue tracks property mutations via ES `Proxy`—mutating `box.x = 12` triggers granular DOM updates without `[...boxes]` spread cloning, though destructuring a `reactive()` object loses reactivity unless wrapped in `toRefs()`. |
| Derived values | `const progress = computed(() => passed.value / target.value)` | `const progress = useMemo(() => passed / target, [passed, target])` | No dependency array! Vue tracks which reactive `.value`s were read automatically. |
| Side effects | `watch(clipId, async (id) => { ... }, { immediate: true })` / `watchEffect(...)` | `useEffect(() => { ... }, [clipId])` | Cleanup registers via `onWatcherCleanup` or `onUnmounted(() => ...)` rather than returning a function from `useEffect`. |
| Props & events | `const props = defineProps<{ clip: Clip }>()` + `const emit = defineEmits<{ save: [boxes: Box[]] }>()` | `function Editor({ clip, onSave }: Props)` | Vue separates downward data (`:clip="clip"`) from upward events (`@save="handleSave"`). Props are readonly. |
| Two-way form binding | `<input v-model="email" />` (or `defineModel<string>()`) | `<input value={email} onChange={e => setEmail(e.target.value)} />` | `v-model` is syntactic sugar for `:modelValue="email" @update:modelValue="email = $event"`. |
| Conditional & list UI | `v-if` / `v-else` and `v-for="clip in clips" :key="clip.id"` | `{cond ? <A/> : <B/>}` and `{clips.map(c => <Row key={c.id}/>)}` | Never put `v-if` and `v-for` on the same element (`v-if` has higher precedence and can't see the loop variable!). |
| Content projection | `<slot />` and `<slot name="header" :item="item" />` | `children` and render props | Scoped slots pass child data back up into parent-authored markup. |
| Global state | **Pinia** `defineStore('auth', () => { ... })` | **Zustand** `create(...)` / React Context | Destructuring state from a Pinia store (`const { user } = useAuthStore()`) drops reactivity! Use `storeToRefs(authStore)` for state/getters, while actions can be destructured directly. |
| Routing & auth guards | `vue-router` (`router.beforeEach((to) => ...)`) | Next.js Middleware / React Router loaders | Central `router.beforeEach` inspects `meta: { roles: [...] }` before any protected view mounts. |
