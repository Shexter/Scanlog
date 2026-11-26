# Lesson 10: Security Hardening, Upload Magic-Byte Validation, Caching & Accessibility

## 1. Concepts (Bridged from FastAPI Middleware, `slowapi` & React A11y)

1. **DRF Scoped Throttling (`AnonRateThrottle` / `UserRateThrottle`) vs FastAPI `slowapi`**
   - In FastAPI, rate limiting usually requires `slowapi` or custom Redis middleware. DRF ships `AnonRateThrottle` (keyed by client IP / `X-Forwarded-For`) and `UserRateThrottle` (keyed by `user.pk` when authenticated, IP fallback) backed directly by Django's `CACHES` (`LocMemCache` locally, Redis in production).
   - **Subtle DRF Gotcha (`backend/accounts/throttles.py:18-26`):** `SimpleRateThrottle.THROTTLE_RATES` binds `api_settings.DEFAULT_THROTTLE_RATES` at **class import time**! Overriding `get_rate(self)` to read `settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][self.scope]` keeps `pytest`'s `settings` fixture overrides working deterministically without module reloads.
2. **Binary Magic-Byte Validation & Stream Rewind (`seek(0)`)**
   - Browser `Content-Type` headers and `.mp4` / `.dcm` filenames are **attacker-controlled strings** (`SimpleUploadedFile("evil.mp4", b"#!/bin/sh...", content_type="video/mp4")`).
   - `validate_uploaded_clip_file` (`backend/scans/validators.py:13-39`) inspects actual binary file signatures:
     - **MP4 (ISO-BMFF):** 4-byte atom size + `"ftyp"` at byte offset `4..8`.
     - **DICOM PS3.10:** 128-byte preamble + `"DICM"` at byte offset `128..132`.
   - **Critical Python I/O Rule:** `uploaded_file.read(132)` advances the file stream cursor to byte `132`! Calling `uploaded_file.seek(0)` immediately afterwards prevents downstream storage writers (`create_clip_submission`) from saving a truncated, corrupt file missing its first 132 bytes!
3. **Defense-in-Depth HTTP Security Headers & `DEBUG=False` TLS Flags**
   - `SecurityHeadersMiddleware` (`backend/config/middleware.py:21-34`) attaches `Content-Security-Policy` (`frame-ancestors 'none'`), `Permissions-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy` to every response, while `backend/config/settings.py:157-166` activates `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, and 1-year `HSTS` whenever `DEBUG=False`.
4. **Explicit Read Caching & Write-Path Invalidation (`0` SQL Queries)**
   - Reference configuration (`GET /api/scan-types/`) is read on nearly every Learner upload, Reviewer rubric panel, and Director page load, yet changes rarely.
   - Caching the default paginated payload under `SCAN_TYPES_LIST_CACHE_KEY` (`backend/credentialing/views.py:47-55`) drops repeat reads to **0 SQL queries** (`tests/test_hardening.py:134-136`), while calling `cache.delete(SCAN_TYPES_LIST_CACHE_KEY)` inside `upsert_scan_type_config` (`backend/credentialing/services.py:130`) and `perform_destroy` guarantees Director rubric/threshold edits appear immediately with zero stale reads!
5. **Keyboard Skip-Link & Landmark Accessibility (`AppLayout.vue`)**
   - Power reviewers tabbing through clinical queues shouldn't press `Tab` five times past navigation links on every screen. Placing `<a href="#main-content" class="skip-link">Skip to main content</a>` (`frontend/src/components/AppLayout.vue:23`) offscreen until `:focus` jumps keyboard focus directly to `<main id="main-content" tabindex="-1">`.

---

## 2. Code Tour (`file:line`)

1. `backend/accounts/throttles.py:18-36` — `LoginRateThrottle` (`scope = "login"`) and `UploadRateThrottle` (`scope = "upload"`) wired into `login_view` (`accounts/views.py:49`) and `ClipViewSet.get_throttles` (`scans/views.py:73-76`).
2. `backend/scans/validators.py:13-39` — `MAX_UPLOAD_BYTES` enforcement + ISO-BMFF `ftyp` / DICOM `DICM` magic-byte checks + `uploaded_file.seek(0)`, invoked inside `ClipSerializer.validate` (`scans/serializers.py:104-109`).
3. `backend/config/middleware.py:21-34` & `backend/config/settings.py:148-166` — `SecurityHeadersMiddleware` + production HSTS/TLS cookie flags.
4. `backend/credentialing/views.py:47-59` & `backend/credentialing/services.py:19,130` — `ScanType` read cache + deterministic write invalidation.
5. `backend/tests/conftest.py:12-16` — `autouse=True` pytest cache reset preventing `LocMemCache` bleed across isolated test functions.
6. `frontend/src/components/AppLayout.vue:23,66,76-91` & `frontend/src/__tests__/a11y.spec.ts:7-21` — Keyboard skip-link + Vitest assertion.

---

## 3. Trace a Spoofed Upload Rejection End-to-End

Follow `backend/tests/test_hardening.py:73-80`:

1. An authenticated Learner submits `POST /api/clips/` (`multipart/form-data`) with `evil.mp4` containing `#!/bin/sh\necho pwned\n` and `Content-Type: video/mp4`.
2. `ClipViewSet` runs `IsAuthenticated` + `IsLearner` permissions and `UploadRateThrottle.allow_request(...)` (`scans/views.py:68-76`).
3. `ClipSerializer.is_valid(raise_exception=True)` calls `ClipSerializer.validate` → `validate_uploaded_clip_file(uploaded_file, "mp4")` (`scans/validators.py:13`).
4. `header = uploaded_file.read(132)` reads `b"#!/bin/sh\necho pwned\n"`, rewinds `uploaded_file.seek(0)`, checks `header[4:8] != b"ftyp"`, and raises `ValidationError` → HTTP `400 Bad Request` **before** `create_clip_submission` ever touches S3/MinIO, PostgreSQL (`Clip.objects.count() == 0`), or Celery!

---

## 4. Why It's Built This Way

- **Zero External Antivirus / Magic C Libraries (`ponytail`)**: Checking 12–132 bytes in pure Python stdlib catches spoofed scripts/HTML/executables with zero `libmagic` OS binary fragility across macOS/Alpine/Debian containers, while `ffmpeg` and `pydicom` further parse full container structure inside isolated worker steps.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: What happens if you delete `uploaded_file.seek(0)`?
Temporarily comment out `uploaded_file.seek(0)` in `backend/scans/validators.py:25` and run `cd backend && uv run pytest tests/test_pipeline_and_storage.py`.

<details>
<summary>Solution</summary>

`test_pipeline_and_storage.py` fails immediately inside `ffmpeg` / `pydicom`! Because `validate_uploaded_clip_file` consumed the first 132 bytes of the uploaded stream, `uploaded_file.read()` in `create_clip_submission` wrote a corrupt file missing its MP4 `ftyp` header or DICOM 128-byte preamble + `DICM` signature! Don't forget to restore `uploaded_file.seek(0)`.
</details>

### Exercise 2: Why did we need `backend/tests/conftest.py`?
Temporarily comment out `cache.clear()` in `backend/tests/conftest.py` and `tests/test_hardening.py` and observe what happens when two tests call `/api/scan-types/` back to back.

<details>
<summary>Solution</summary>

`pytest-django` rolls back PostgreSQL/SQLite transactions between tests, **not** Django's in-memory `LocMemCache`! Without clearing `cache` in `conftest.py`, cached `ScanType` rows or rate-limit buckets from Test A survive into Test B even though Test A's DB rows were rolled back.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why is checking `uploaded_file.content_type == "video/mp4"` and `filename.endswith(".mp4")` completely insufficient for file upload security?**
<details>
<summary>Answer</summary>

Both the filename and `Content-Type` multipart header are arbitrary text set by the HTTP client (`curl -F "file=@payload.html;type=video/mp4;filename=clip.mp4"`). Only inspecting actual container magic bytes (`ftyp` at offset `4..8` or `DICM` at `128..132`) and re-encoding media server-side verifies file structure.
</details>

2. **Why must any Django/Python file validator call `uploaded_file.seek(0)` after reading header bytes?**
<details>
<summary>Answer</summary>

Django's `UploadedFile` (`InMemoryUploadedFile` / `TemporaryUploadedFile`) wraps a stateful stream cursor. Reading `N` bytes advances the pointer by `N`; without `seek(0)`, subsequent `.read()` or `storage.save()` calls start at offset `N`, silently corrupting every valid upload!
</details>

3. **Why do we apply `AnonRateThrottle` on `/api/auth/login/` (`10/min`) separately from `UserRateThrottle` on `/api/clips/` (`30/hour`)?**
<details>
<summary>Answer</summary>

Login attempts arrive from unauthenticated clients (throttled tightly per IP to block credential stuffing/brute force), whereas clip uploads come from authenticated Learners who may share hospital NAT IPs—keying `UserRateThrottle` by `user.pk` prevents one busy Learner from exhausting a colleague's upload quota on the same clinic Wi-Fi!
</details>

4. **What are the two classic bugs with manual read caching (`cache.get` / `cache.set`), and how does `ScanTypeViewSet` avoid both?**
<details>
<summary>Answer</summary>

1. *Caching filtered query results under one key:* `ScanTypeViewSet.list` only reads/writes `SCAN_TYPES_LIST_CACHE_KEY` when `not request.query_params`.
2. *Stale reads after writes:* `upsert_scan_type_config` and `perform_destroy` explicitly call `cache.delete(SCAN_TYPES_LIST_CACHE_KEY)` alongside a bounded 300-second TTL safety net.
</details>

5. **Why does `<main id="main-content" tabindex="-1">` include `tabindex="-1"` alongside `<a href="#main-content" class="skip-link">`?**
<details>
<summary>Answer</summary>

`<main>` is not natively focusable (`tabindex="-1"` allows programmatic/anchor focus without adding `<main>` itself into the normal sequential `Tab` order), ensuring browsers and screen readers reliably move keyboard focus past the header nav when activating `#main-content`.
</details>
