# ScanLog Architecture Decision Records (DECISIONS.md)

This document records the core architectural decisions for **ScanLog**, including context, rejected alternatives, and consequences. Every ADR is numbered (`ADR-0001` … `ADR-0010`) and cross-referenced in OpenSpec proposals and `learn/` lessons.

---

## ADR-0001: Monorepo Layout (`backend/`, `frontend/`, `eval/`, `learn/`)

- **Status:** Accepted
- **Context:** ScanLog combines a Django 5 + DRF + Celery backend, a Vue 3 + TypeScript + Vite SPA whose API client is generated directly from Django's OpenAPI schema (`drf-spectacular`), a synthetic PHI redaction benchmark (`eval/`), and a milestone-by-milestone study harness (`learn/`).
- **Decision:** Keep all four concerns in a single repository (`backend/`, `frontend/`, `eval/`, `learn/`, plus root `docker-compose.yml` and `Makefile`).
- **Alternatives Considered:**
  - *Split backend and frontend repositories:* Forces cross-repo PR choreography every time a DRF serializer changes and breaks atomic TDD commits linking backend schema changes to regenerated TypeScript clients.
  - *Django templates + Vue islands (no Vite SPA):* Simpler deployment, but gives up modern Vue Router, Pinia store patterns, and OpenAPI client codegen that match target cloud-team co-op stacks.
- **Consequences:** One `git log` captures the full red→green progression across API, worker, UI, and lessons; CI runs backend and frontend checks in parallel jobs from a single workflow.

---

## ADR-0002: Django Session Authentication + HttpOnly Cookie + CSRF over JWT

- **Status:** Accepted
- **Context:** ScanLog is a browser-only web platform handling sensitive QA workflows and clinical-style audit trails, with no third-party mobile SDK consumers (mobile apps are explicitly out of scope).
- **Decision:** Use Django's built-in database/Redis-backed session authentication (`SessionAuthentication`) with `HttpOnly`, `SameSite=Lax` cookies and Django CSRF protection (`csrftoken` header handshake from the Vue API client).
- **Alternatives Considered:**
  - *Stateless JWT (`djangorestframework-simplejwt`) in `localStorage` or memory:* Storing tokens in `localStorage` exposes credentials to XSS exfiltration; storing refresh tokens in `HttpOnly` cookies re-introduces CSRF handling anyway while losing instant server-side revocation when a Program Director deactivates a user or changes their role.
- **Consequences:** Role changes and user deactivation take effect on the very next request without token blocklist plumbing; Vite proxies `/api` in local dev (and prod shares a root domain or CORS/CSRF allowlist) so browser cookie semantics remain predictable.

---

## ADR-0003: Celery + Redis Task Chain + Celery Beat over Synchronous / In-Process Tasks

- **Status:** Accepted
- **Context:** De-identifying a multi-frame DICOM or 5-second 30fps MP4 clip requires frame extraction, DICOM tag scrubbing, OCR inference, and H.264 re-encoding — work taking hundreds of milliseconds to several seconds that would block WSGI/ASGI HTTP workers and time out uploads.
- **Decision:** Execute de-identification asynchronously via a **Celery task chain** backed by Redis (`extract_frames` → `scrub_dicom_tags` → `detect_burned_in_text` → `apply_redaction` → `await_human_confirmation`), paired with **Celery Beat** for periodic retention cleanup of raw quarantine objects after confirmation.
- **Alternatives Considered:**
  - *FastAPI/Starlette-style `BackgroundTasks` or Python threads inside Gunicorn:* Dies silently on worker recycle, offers no retry/backoff visibility, and starves API latency under CPU-heavy OCR.
  - *Django-Q2 / Huey:* Lighter weight, but Celery is the industry standard across Django production teams (including medical imaging cloud teams) and supports explicit `chain()` step tracking per clip.
- **Consequences:** Each pipeline stage records timing and failure state on the `Clip` record for UI observability; unit/pipeline tests can run deterministically via `CELERY_TASK_ALWAYS_EAGER=True` while Docker Compose runs real worker + beat processes.

---

## ADR-0004: Dual-Prefix Quarantine-Until-Confirmed & Raw Media Purge

- **Status:** Accepted
- **Context:** Automated OCR cannot guarantee 100.0% recall across every ultrasound font, gain setting, or low-contrast overlay, yet reviewers also need to *remove* false-positive black boxes that obscure diagnostic anatomy — which is impossible if pixels are destructively overwritten in place without a source copy during review.
- **Decision:** Every uploaded Clip enters `quarantined` status using two S3/MinIO prefixes:
  1. `quarantine/raw/`: DICOM tags stripped immediately on ingest; accessible **only** to Celery workers and short-lived signed URLs issued exclusively to the assigned Reviewer or Program Director inside the redaction editor.
  2. `clean/redacted/`: Browser-playable H.264 MP4 with current `RedactionBox` coordinates burned into frames.
  While `quarantined`, the uploading **Learner** sees clip metadata and pipeline status only — **zero video playback URLs** are issued to learners until a Reviewer or Director confirms redaction. Confirmation marks `redaction_status="confirmed"` and schedules `quarantine/raw/` deletion via Celery Beat.
- **Alternatives Considered:**
  - *Auto-publish immediately after OCR:* Unacceptable clinical privacy posture; a single missed MRN leaks PHI into peer/learner browsers.
  - *Allow learners to stream their own unredacted upload:* Risks caching unredacted frames on shared hospital workstations.
- **Consequences:** Strongest defense-in-depth PHI story; modifying redaction boxes re-renders `clean/redacted/` cleanly from `quarantine/raw/` until human sign-off locks it.

---

## ADR-0005: Static-Overlay Sampling Optimization for Ultrasound OCR

- **Status:** Accepted
- **Context:** Running full-frame OCR (Tesseract) on all 150 frames of a 5-second ultrasound cine loop is redundant and slow because ultrasound machine patient banners, probe markers, depth scales, and institution headers occupy fixed pixel coordinates across the entire cine loop.
- **Decision:** Sample $k$ evenly spaced keyframes (default $k = 5$, always including first, middle, and last frame; $k = 1$ for single-frame images), run OCR on preprocessed high-contrast crops/frames, merge overlapping bounding boxes across sampled frames via IoU/union clustering + safety padding, and apply the unified `RedactionBox` set across **all** frames during video rendering.
- **Alternatives Considered:**
  - *Per-frame OCR on every frame:* ~25–30x slower CPU cost with negligible recall gain on stationary machine overlays.
  - *Fixed top-banner crop only (hardcoded pixel strip):* Fast, but misses vendor layouts that print patient IDs along bottom bars or side margins; full-frame keyframe OCR catches top, bottom, and corner overlays vendor-agnostically.
- **Consequences:** Cuts per-clip OCR latency dramatically while preserving recall on varied overlay positions; `eval/` measures exact precision, recall, and per-clip wall time to verify the trade-off empirically.

---

## ADR-0006: S3-Compatible Storage (MinIO Locally) Served Exclusively via Presigned URLs

- **Status:** Accepted
- **Context:** Serving MP4/DICOM media through Django Python processes ties up workers, and public S3 buckets would let anyone with a leaked URL view clinical training clips indefinitely.
- **Decision:** Store all clip objects in private S3-compatible buckets (`django-storages` + `boto3`, MinIO in Docker Compose) with public anonymous access disabled. Django issues short-lived presigned GET URLs (e.g. 5–15 minute TTL) **only after** passing DRF object-level permission and quarantine checks, logging an `AuditEvent` on URL issuance.
- **Alternatives Considered:**
  - *Local filesystem `MEDIA_ROOT` served by Nginx `X-Accel-Redirect`:* Breaks horizontal scaling across stateless app/Celery containers and diverges from cloud S3 deployment.
  - *Public-read S3 bucket with unguessable UUID keys:* Violates least privilege; shared links never expire and bypass audit logging.
- **Consequences:** Identical `boto3` storage code runs locally against MinIO and in production against AWS S3 / Cloudflare R2 / Tigris; every media view is authenticated, authorized, time-bounded, and audited.

---

## ADR-0007: Cohort Auto-Routing & Strict Per-Assignee Object-Level Permissions

- **Status:** Accepted
- **Context:** ScanLog has three roles (`Learner`, `Reviewer`, `Program Director`) via Django Groups plus custom DRF permission classes. Without object-level checks, a Learner or Reviewer could enumerate another user's clips via `/api/clips/<uuid>/` (IDOR).
- **Decision:**
  - Group users into `Cohort`s. On clip upload, a service function automatically assigns the Reviewer in the Learner's `Cohort` with the fewest open reviews (with manual reassignment available to Program Directors).
  - Enforce object-level rules in both QuerySet filtering (`get_queryset`) **and** `has_object_permission`:
    - **Learner:** Own clips only (and no playback URL while `quarantined`).
    - **Reviewer:** **Only** clips currently assigned to them — never unassigned or other reviewers' clips.
    - **Program Director:** Full read/manage access within managed cohorts, rubric/threshold configuration, and audit log search.
- **Alternatives Considered:**
  - *Third-party row-permission tables (`django-guardian`):* Adds per-row DB join overhead and migration noise when domain ownership (`Clip.learner`, `Clip.assigned_reviewer`, `Cohort`) already expresses the exact access graph cleanly.
  - *Allow any Reviewer to read all clips:* Simpler queue, but violates minimum-necessary PHI exposure prior to redaction confirmation.
- **Consequences:** Zero extra permission-join tables (`ponytail`); crisp pytest matrix proving cross-learner and cross-reviewer IDOR attempts fail.

---

## ADR-0008: Domain Simplification — One `Clip` Equals One Logged Scan Entry

- **Status:** Accepted
- **Context:** Hospital PACS systems model a hierarchy (`Patient` → `Study/Exam` → `Series` → `Instance/Clip`), whereas POCUS training logbooks track reviewed cine loops per `ScanType` toward credentialing targets.
- **Decision:** Model `Clip` as the single primary upload and review unit tagged with one `ScanType` (`CONTEXT.md` explicitly avoids `Study`/`Exam`). A `Clip` increments a Learner's `ScanType` credentialing progress **if and only if** `redaction_status == "confirmed"` **and** its latest `Review` meets the `ScanType` Rubric's passing criteria.
- **Alternatives Considered:**
  - *Multi-clip `ScanExam` parent entity:* Realistic for billing PACS workflows, but multiplies upload forms, partial-redaction states, and review-queue joins without helping demonstrate Django/DRF/Celery/Vue mastery.
- **Consequences:** Clean schema, unambiguous progress-bar SQL aggregation, and straightforward upgrade path if multi-view exams were ever needed (`ScanExam` FK on `Clip`).

---

## ADR-0009: Dual-Mode Test & TDD Strategy (Fast Host `uv` + Full Docker Parity)

- **Status:** Accepted
- **Context:** Strict TDD requires running tests dozens of times per session (committing failing tests before implementation), which stalls if every test run spins up full Docker containers — yet Postgres-specific behavior, MinIO presigning, and Playwright E2E must still be verified in realistic environments.
- **Decision:**
  - Use `pytest-django` + `factory_boy` for backend unit/API/permission/query-count tests (`django_assert_num_queries`), runnable in <2s via `uv run pytest` (and against PostgreSQL in Docker/CI).
  - Use `Vitest` + `@vue/test-utils` for Vue components (especially the canvas scrubber/redaction editor) and `Playwright` for end-to-end role journeys.
  - Enforce explicit service functions (`services.py`) over Django signals so business side effects (reviewer auto-assignment, Celery enqueue, `AuditEvent` creation) are traceable and unit-testable without hidden ORM hooks.
- **Alternatives Considered:**
  - *Django `TestCase` (`unittest`) + fixtures JSON:* Verbose boilerplate and brittle static fixtures compared to `factory_boy` + `pytest` parametrization.
  - *Signals (`post_save`) for pipeline triggers and audit rows:* Infamous for firing unexpectedly in factories/migrations and obscuring control flow for newcomers to Django.
- **Consequences:** Sub-second red→green feedback loop, explicit control flow for `learn/` code tours, and ≥85% backend coverage enforced in GitHub Actions.


---

## ADR-0010: Pure-Python ReportLab PDF Export over Native Cairo/Pango WeasyPrint

- **Status:** Accepted
- **Context:** Learners export a downloadable PDF logbook summarizing reviewed scan counts against illustrative credentialing thresholds (`/api/credentialing/logbook.pdf`). While `WeasyPrint` renders HTML/CSS to PDF, it dynamically links against system `pango`, `cairo`, and `gobject` C shared libraries via `cffi` — a notorious source of `OSError: cannot load library 'libgobject-2.0'` crashes on macOS Apple Silicon host `uv` virtualenvs unless `DYLD_FALLBACK_LIBRARY_PATH` is manually exported.
- **Decision:** Generate PDF logbooks with `ReportLab` (`reportlab.platypus`), which ships self-contained wheels across macOS arm64 and Linux x86_64/arm64 with zero external shared-library dependencies.
- **Alternatives Considered:**
  - *WeasyPrint:* Richer CSS grid styling, at the cost of fragile host `dlopen` setup and ~180 MB of extra Pango/Cairo/font packages inside slim Python containers.
  - *Browser `window.print()` only:* Requires zero backend code, but cannot emit a verifiable server-side `logbook.exported` `AuditEvent` tied to the exact generated artifact.
- **Consequences:** Deterministic `%PDF-1.4` generation in `<15 ms` identically in host `uv run pytest`, Docker Compose, and GitHub Actions CI, with server-side RBAC and `AuditEvent` logging.
