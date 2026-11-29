# ScanLog Technical Interview Prep (`learn/interview.md`)

> **Honesty note for interviews:** Be upfront about using AI coding tools to accelerate scaffolding while owning architectural choices, verification, evaluation design, and debugging. Walk interviewers through specific trade-offs (`DECISIONS.md`), failing-first tests (`git log`), and measured benchmark numbers (`eval/results.md`).

---

## 1. Spoken 60-Second Project Pitch

> "I built **ScanLog**, a full-stack point-of-care ultrasound training logbook, burned-in PHI redaction pipeline, and QA review platform using **Django 5, Django REST Framework, Celery, PostgreSQL, S3/MinIO, and Vue 3 with TypeScript and Pinia**.
>
> It tackles two real workflow gaps in clinical ultrasound training: tracking reviewed scan counts toward credentialing targets, and stripping patient identifiers that ultrasound machines burn directly into video pixels—not just DICOM metadata tags.
>
> When a Learner uploads an MP4 or DICOM cine loop, Django locks the clip in a **quarantine** state where zero learner playback URLs can be issued, auto-assigns the least-loaded Reviewer in their cohort, and triggers a **5-stage Celery chain**: frame extraction, NEMA DICOM PS3.15 tag scrubbing, temporal-median keyframe OCR, FFmpeg pixel redaction, and human sign-off.
>
> Because patient overlays sit at fixed screen coordinates across cine loops, we run OCR on a temporal median of **5 sampled keyframes instead of all 45 frames**—suppressing moving B-mode speckle noise and processing a 45-frame clip in **about 0.5 seconds** (`476 ms` mean) at **98.9% recall (`89/90`)** and **88.1% precision** on our synthetic PHI benchmark, before a Reviewer confirms boxes on an interactive `<canvas>` scrubber."

---

## 2. Spoken 3-Minute Architecture Walkthrough Script

1. ** Problem & Trust Boundary (0:00–0:35):**
   - Start at the upload trust boundary (`backend/scans/validators.py:13-39` and `backend/scans/views.py:78-88`).
   - Learners upload MP4 or DICOM clips; DRF enforces `UploadRateThrottle`, verifies binary magic bytes (`ftyp` at byte `4..8` or `DICM` at byte `128..132`, rewinding `seek(0)`), writes raw bytes to private `quarantine/raw/` storage, assigns the least-loaded cohort Reviewer (`scans/services.py:49-76`), and schedules the Celery chain via `transaction.on_commit()` (`scans/services.py:108-112`) so workers never race an uncommitted Postgres transaction.

2. **5-Stage Async De-Identification Pipeline & Quarantine (0:35–1:40):**
   - Trace `backend/scans/tasks.py:38-206` (`chain(extract_frames.s(), scrub_dicom_tags.s(), detect_burned_in_text.s(), apply_redaction.s(), await_human_confirmation.s())`):
     1. `extract_frames` normalizes DICOM/MP4 pixel frames into H.264 and probes dimensions via `ffprobe`.
     2. `scrub_dicom_tags` (`scans/dicom_scrub.py:140-209`) applies NEMA PS3.15 Annex E Table E.1-1 tag blanking/deletion, strips `50xx`/`60xx` curve/overlay bitplanes, remaps UIDs while preserving standard `1.2.840.10008.*` transfer syntaxes, and sets `BurnedInAnnotation="YES"` until human pixel verification finishes.
     3. `detect_burned_in_text` (`scans/ocr.py:173-224`) samples up to 5 evenly spaced keyframes, computes a pixelwise temporal median across frames so moving cardiac/lung speckle averages out while stationary burned-in text stays sharp, runs `2x` bicubic inverted Tesseract `--psm 11`, and merges boxes in normalized `[0, 1]` coordinates.
     4. `apply_redaction` burns black boxes across all frames via `ffmpeg` `drawbox` into `clean/redacted/`.
     5. `await_human_confirmation` parks the clip in `quarantined` status. While quarantined, `build_clip_stream_urls` (`scans/services.py:176-216`) raises HTTP `403 PermissionDenied` if a Learner requests `/stream/`, and Celery Beat (`purge_confirmed_raw_media`, `scans/tasks.py:209-233`) deletes raw media once confirmed.

3. **Role-Isolated API, Vue 3 `<canvas>` Workbench & Verification (1:40–3:00):**
   - On the API side, object-level isolation is enforced at **both** layers (`ADR-0007`): `visible_clips_for` (`scans/services.py:23-47`, paired with `select_related`/`prefetch_related` verified by `django_assert_max_num_queries`) and `ClipObjectPermission` (`accounts/permissions.py:51-82`). Auth uses `SessionAuthentication` + `HttpOnly`, `SameSite=Lax` cookies + CSRF rotation (`accounts/views.py:48-76`), avoiding `localStorage` XSS token theft and giving instant session revocation.
   - On the frontend, `openapi-typescript` generates TypeScript schemas directly from `drf-spectacular` (`frontend/src/api/schema.d.ts`). `ClipViewer.vue` (`frontend/src/components/ClipViewer.vue:90-245`) pairs HTML5 `<video>` frame-stepping with a normalized `[0, 1]` `<canvas>` overlay so Reviewers can draw, drag, or delete false-positive OCR boxes, confirm redaction, score ScanType rubrics, and drop millisecond-anchored feedback notes.
   - Close with verification: `94%` backend pytest coverage, Vitest component specs, and a Chromium Playwright E2E test (`frontend/e2e/scanlog.spec.ts`) exercising Reviewer → Learner → Program Director end to end.

---

## 3. Top 15 Likely Technical Interview Questions & Code-Grounded Answers

### Q1: Why did you choose Django `SessionAuthentication` + CSRF cookies over JWTs (`ADR-0002`)?
- **Where in code:** `backend/config/settings.py:148-174`, `backend/accounts/views.py:34-85`, `frontend/src/api/client.ts:28-88`, `frontend/vercel.json:2-7`.
- **Answer:** ScanLog is a browser SPA with no native mobile SDK consumers. Storing JWTs in `localStorage` makes credentials readable by any XSS gadget; putting JWT refresh tokens in `HttpOnly` cookies still requires CSRF protection anyway while losing immediate server-side revocation when a Program Director deactivates an account or changes a user's role. With Django sessions (`HttpOnly`, `SameSite=Lax`) plus Vercel's `/api/:path*` edge rewrite keeping cookies first-party in split deployments, role/active checks hit the server cleanly and sessions revoke instantaneously on logout or deactivation. Notice we also explicitly call `SessionAuthentication().enforce_csrf(request)` inside `login_view` (`accounts/views.py:52`) to prevent **Login-CSRF** (which DRF skips by default on anonymous requests!) and rotate the CSRF token immediately after `django.contrib.auth.login()` rotates the session key.

### Q2: How do you prevent IDOR (Insecure Direct Object Reference) so Learners and Reviewers cannot read each other's clips by guessing UUIDs?
- **Where in code:** `backend/scans/services.py:23-47`, `backend/accounts/permissions.py:51-82`, `backend/scans/views.py:66-76`, `backend/tests/test_auth_permissions.py:65-145`.
- **Answer:** Defense in depth across two DRF hooks (`ADR-0007`):
  1. `ClipViewSet.get_queryset()` delegates to `visible_clips_for(user)`, scoping SQL `WHERE` clauses (`learner=user` for Learners, `assigned_reviewer=user` for Reviewers, full queryset for Program Directors). An unauthorized UUID returns `404` before even loading into Python—preventing existence enumeration.
  2. `ClipObjectPermission.has_object_permission()` re-verifies ownership/assignment whenever `self.get_object()` runs on detail and `@action(detail=True)` endpoints (`stream`, `redactions`, `confirm-redaction`, `review`, `feedback-notes`), guarding against any future developer calling `Clip.objects.get()` directly.

### Q3: What is a subtle DRF permission footgun that FastAPI developers often get bitten by?
- **Where in code:** `backend/scans/views.py:96-196`, `learn/README.md:90`.
- **Answer:** In DRF, `BasePermission.has_object_permission()` is **not** called automatically on `list` or `create`, and inside custom `@action(detail=True)` methods it **only** executes if the view calls `self.get_object()`! If you write `clip = get_object_or_404(Clip, pk=pk)` inside a custom `@action`, `has_object_permission` is completely bypassed. Every detail `@action` in `ClipViewSet` calls `clip = self.get_object()` on its first line.

### Q4: How did you prevent N+1 SQL query explosions on `/api/clips/` and `/api/credentialing/progress/`, and how do your tests prove it?
- **Where in code:** `backend/scans/services.py:25-32`, `backend/credentialing/services.py:19-51`, `backend/tests/test_drf_api.py:67-112`.
- **Answer:** Django QuerySets evaluate lazily and synchronously—unlike SQLAlchemy 2 async where an unloaded relationship raises `MissingGreenlet`, Django silently fires an extra `SELECT` per row inside serializer loops!
  - In `visible_clips_for`, we chain `.select_related("learner", "scan_type", "cohort", "assigned_reviewer", "review", "review__reviewer")` (SQL `LEFT OUTER JOIN` for `ForeignKey`/`OneToOneField`) and `.prefetch_related("redaction_boxes")` (a single batched `WHERE clip_id IN (...)` query for reverse `1:N`).
  - In `compute_learner_progress`, we compute `confirmed_passing_count`, `needs_work_count`, and `pending_count` in **one single SQL query** using conditional aggregation (`Count("clips", filter=Q(...))`).
  - In `test_drf_api.py`, we wrap list calls inside `pytest-django`'s `django_assert_max_num_queries(5)` after seeding 12 clips with reviews and boxes, proving query count stays $O(1)$ regardless of page size.

### Q5: Why did you wrap `enqueue_deid_pipeline` inside `transaction.on_commit(...)` instead of calling `.delay()` directly inside `@transaction.atomic`?
- **Where in code:** `backend/scans/services.py:80-113`.
- **Answer:** `create_clip_submission` runs inside `@transaction.atomic`. If you push `extract_frames.delay(str(clip.id))` onto Redis **before** PostgreSQL commits the outer HTTP transaction, a fast Celery worker frequently pops the Redis message in <2 ms and runs `Clip.objects.get(pk=clip_id)` while the `INSERT` is still uncommitted under `READ COMMITTED` isolation—crashing with `Clip.DoesNotExist`! Scheduling dispatch on `transaction.on_commit()` guarantees the row and `quarantine/raw/` object both exist before Redis receives the job.

### Q6: What happens if a Celery worker crashes mid-OCR and retries `detect_burned_in_text`? How did you make the task chain idempotent?
- **Where in code:** `backend/scans/tasks.py:111-151`.
- **Answer:** Celery tasks follow *at-least-once* delivery semantics, and we pass primitive `clip_id: str` strings (never stale pickled ORM instances) between stages (`chain(extract_frames.s(clip_id), scrub_dicom_tags.s(), ...)`). In `detect_burned_in_text` (`scans/tasks.py:128`), before `RedactionBox.objects.bulk_create(...)`, we run `clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).delete()`. That makes retries 100% idempotent (zero duplicate OCR boxes) while preserving any `source="manual"` boxes drawn by a Reviewer!

### Q7: Why isn't stripping DICOM header tags sufficient for ultrasound de-identification, and how does `dicom_scrub.py` handle NEMA PS3.15 properly?
- **Where in code:** `backend/scans/dicom_scrub.py:21-209`, `backend/scans/tasks.py:154-206`.
- **Answer:** Ultrasound machines routinely burn patient banners right into pixel intensities (`PixelData`), and legacy machines also tuck bitmap annotations into `60xx` Repeating Overlay Planes. Our scrubber (`dicom_scrub.py`):
  1. Applies NEMA PS3.15 Annex E Table E.1-1 actions: Type 2 tags (`PatientName`, `PatientID`, `PatientBirthDate`, `AccessionNumber`) are blanked (`Z` action) so strict DICOM parsers don't reject missing required tags, while Type 3 tags (`InstitutionName`, `OperatorsName`, `DeviceSerialNumber`), private tags (`remove_private_tags()`), and `50xx`/`60xx` repeating groups are deleted (`X` action).
  2. Remaps instance UIDs (`StudyInstanceUID`, `SOPInstanceUID`) via `2.25.<uuid_int>` deterministic mapping **without** touching standard DICOM UIDs starting with `1.2.840.10008.` (like `TransferSyntaxUID` or `SOPClassUID`, which would break decoders!).
  3. Implements a **two-stage metadata state machine**: Stage 2 sets `BurnedInAnnotation (0028,0301) = "YES"` and `PatientIdentityRemoved (0012,0062) = "NO"` because pixel PHI has not been human-verified yet; only when a Reviewer clicks **Confirm Redaction** (`confirm_clip_redaction`) is the clip promoted out of quarantine (`ADR-0004`).

### Q8: How do you process a 45-frame ultrasound cine loop in ~0.5 s (`476 ms` mean) while catching `98.9%` (`89/90`) of burned-in PHI lines at `88.1%` precision?
- **Where in code:** `backend/scans/ocr.py:58-224`, `eval/run_eval.py`, `eval/results.md`.
- **Answer:** Two domain-specific insights (`ADR-0005`):
  1. **Stationary overlays vs moving speckle:** Patient banners, MRNs, and probe headers remain at fixed pixel coordinates throughout a cine loop while acoustic speckle inside the fan sector fluctuates frame-to-frame. Instead of running Tesseract on every single frame, we sample $k = 5$ evenly spaced keyframes out of 45 and compute their **pixelwise temporal median** (`np.median(stack, axis=0)` in `scans/ocr.py:72`)! Stationary text survives unchanged while transient bright speckle spots average down, keeping the OCR stage around `358 ms` (`476 ms` end-to-end with FFmpeg H.264 re-encoding).
  2. **Recall-first calibration + human quarantine:** Ultrasound displays light text on dark backgrounds; Tesseract 5 LSTM models are trained on dark ink on white paper. We upscale `2x` bicubic, invert (`ImageOps.invert`), apply gentle autocontrast, and run `--oem 3 --psm 11` (sparse text) with calibrated confidence thresholds (`55` standard / `72` high-gain) plus safety padding. On our 30-clip, 90-PHI-region benchmark (`eval/results.md`), recall is **98.9% (`89/90`)** and precision is **88.1% (`89/101`, `93.2%` F1)**—and that `1/90` miss is the exact empirical reason ScanLog holds every clip in quarantine (`ADR-0004`) until a human Reviewer inspects `<ClipViewer />` and signs off.

### Q8b: Isn't that 98.9% circular? You drew the PHI yourself.
- **Where in code:** `eval/run_eval.py` (`STRESS_SUITES`), `eval/results.md` ("Stress Suites", "What This Benchmark Does Not Show").
- **Answer:** Yes, partly. The headline suite is static, horizontal, Faker text that matches the detector's static-overlay assumption, so 98.9% only holds for that setup. The eval also runs stress suites that break the assumption: a ticking clock and frame counter (caught, because the digits stay in one place), a caliper label on 6 of 45 frames (mostly missed, because the temporal median erases it), text rotated 90° (missed, because Tesseract runs in horizontal mode), 9 px text, and text over the sector. `apply_redaction` also re-runs OCR on the burned output (`Clip.residual_text_detected`). It shares the detector's blind spots, though, so it's only a hint. The real safety net is still quarantine plus human sign-off (`ADR-0004`).

### Q9: Why store coordinates on `RedactionBox` as normalized `[0.0, 1.0]` floats instead of raw pixel coordinates?
- **Where in code:** `backend/scans/models.py:130-156`, `backend/scans/media.py:71-118`, `frontend/src/components/ClipViewer.vue:90-145`.
- **Answer:** An ultrasound clip might be `640x480`, `800x600`, or `1920x1080` in storage, while a Reviewer's responsive browser `<video>`/`<canvas>` container renders at `742x556` CSS pixels on a laptop or `1024x768` on an external monitor. Storing `(x, y, width, height)` in `[0, 1]` means `<ClipViewer />` simply multiplies by `canvas.width` / `canvas.height` on screen resize without aspect-ratio math bugs, and `burn_redaction_boxes_mp4` multiplies by probed `video_width` / `video_height` when generating `ffmpeg` `drawbox` filters—with database `CheckConstraint`s enforcing `0 <= x, y, width, height <= 1`.

### Q10: Why serve clips via S3v4 presigned URLs instead of streaming bytes through Django or using a public S3 bucket (`ADR-0006`)?
- **Where in code:** `backend/scans/storage.py:92-128`, `backend/scans/services.py:176-216`.
- **Answer:** Streaming 50 MB cine loops through Python Gunicorn workers ties up worker threads/processes and blows up memory, whereas making an S3 bucket public means any leaked URL stays world-readable forever and bypasses audit trails. Instead, the S3/MinIO bucket has public access completely disabled; `GET /api/clips/<id>/stream/` runs `ClipObjectPermission` + quarantine checks (`Learner` receives `403 PermissionDenied` while `is_quarantined`), logs a `CLIP_VIEWED` `AuditEvent`, and mints a 10-minute `s3v4` presigned `GET` URL directly to object storage.

### Q11: Coming from React, what are the biggest Vue 3 `<script setup>` + Pinia mental-model shifts demonstrated in ScanLog?
- **Where in code:** `frontend/src/components/AppLayout.vue:6-10`, `frontend/src/components/ClipViewer.vue:18-80,235-245`, `frontend/src/stores/auth.ts:7-77`.
- **Answer:** Three big differences from React Hooks + Zustand:
  1. **`<script setup>` runs ONCE on component mount, not on every render!** In React, top-level variables recompute every render; in Vue, derived state **must** be wrapped in `computed(() => ...)` (`ClipViewer.vue:70-80`) or `watch(...)`—copying `const local = props.boxes` at top level snapshots the initial prop forever!
  2. **Automatic fine-grained Proxy dependency tracking:** `computed()` and `watchEffect()` track every `.value` read at runtime—zero stale-closure `useEffect` dependency arrays! Inside `<script setup>` you read/write `currentMs.value`, while `<template>` auto-unwraps top-level `ref`s (`{{ currentMs }}`).
  3. **Pinia destructuring trap (`storeToRefs`):** Destructuring `const { user } = useAuthStore()` extracts the current value once and breaks reactivity (`AppLayout.vue:8` uses `const { user, isAuthenticated } = storeToRefs(authStore)`, while actions like `authStore.logout` can be called directly).

### Q12: Why put business logic in explicit `services.py` modules instead of Django Signals (`post_save`) or fat Serializer `.create()` methods (`ADR-0009`)?
- **Where in code:** `backend/scans/services.py`, `backend/reviews/services.py`, `backend/credentialing/services.py`, `backend/audit/services.py`.
- **Answer:** Django `post_save` signals decouple cause from effect in ways that hurt maintainability: creating a `ClipFactory()` in a unit test or data migration unexpectedly triggers reviewer assignment, audit rows, or Celery tasks unless mocked everywhere! Keeping serializers strictly focused on input/output schema validation (`scans/serializers.py` + `scans/validators.py`), ViewSets thin (`scans/views.py`), and multi-model transactions explicit inside `@transaction.atomic` functions in `services.py` makes every side effect (`assign_least_loaded_reviewer`, `transaction.on_commit`, `record_audit_event`, `cache.delete`) readable top-to-bottom in one place.

### Q13: Look at `Clip.counts_toward_credentialing` (`scans/models.py`)—why did you query `Review.objects.filter(...)` instead of reading `self.review.is_passing`?
- **Where in code:** `backend/scans/models.py:120-128`, `backend/credentialing/services.py:24-50`.
- **Answer:** Unlike SQLAlchemy's `Session` Identity Map, **Django's ORM has no session-wide identity map**! If `clip.review` was accessed once earlier in memory and another function later updates that `Review` via a separate model instance (`review.is_passing = True; review.save()`), `clip.review` in memory still holds the stale cached Python object until `clip.refresh_from_db()`! On single-instance checks (`counts_toward_credentialing`), querying `Review.objects.filter(clip_id=self.pk, is_passing=True).exists()` avoids stale reverse `OneToOneField` caches, while bulk dashboard views (`compute_learner_progress`) aggregate directly in SQL via `Count("clips", filter=Q(...))`.

### Q14: How do you validate uploaded medical media safely before handing bytes to `ffmpeg` or `pydicom`?
- **Where in code:** `backend/scans/validators.py:13-39`, `backend/tests/test_hardening.py:64-105`.
- **Answer:** Never trust client `Content-Type` headers or `.mp4`/`.dcm` extensions. `validate_uploaded_clip_file` enforces `MAX_UPLOAD_BYTES` first, reads only the first `132` bytes, **immediately rewinds `uploaded_file.seek(0)`** so downstream readers don't receive a truncated stream, and verifies container magic signatures (`b"ftyp"` at bytes `4..8` for ISO-BMFF MP4; `b"DICM"` at bytes `128..132` after the 128-byte PS3.10 preamble for DICOM). Malformed payloads fail fast with HTTP `400` before touching S3, Postgres, or Celery, and `ffmpeg` invocations in `scans/media.py` pass argument lists (`subprocess.run(["ffmpeg", ...], shell=False)`)—never shell-interpolated strings—eliminating command injection.

### Q15: If ScanLog grew from one residency cohort (30 learners) to 50 hospitals uploading 100,000 cine loops/day, what breaks first and how would you scale it?
- **Where in code:** `backend/scans/services.py:96-105`, `backend/scans/tasks.py`, `backend/credentialing/views.py:47-55`.
- **Answer:** Three concrete bottlenecks in exact order of failure:
  1. **Multipart upload bytes flowing through Gunicorn (`scans/services.py:97`):** Reading 100 MB uploads through Django RAM saturates web workers first. **Upgrade path:** Issue a **presigned S3 `POST`/`PUT` policy** (with S3 `content-length-range` condition) directly to `quarantine/raw/` from the browser, then trigger the Celery chain via an S3 object-created webhook or `/complete-upload/` callback.
  2. **CPU-bound `ffmpeg` + `tesseract` sharing one Celery queue:** Heavy video encodes will delay fast DICOM tag scrubs. **Upgrade path:** Route Celery queues by workload (`celery -Q io_fast` vs autoscaled spot CPU workers `-Q media_ocr`), and swap `pytesseract` subprocess forks for a warm batched ONNX text detector (e.g., DBNet / PaddleOCR ONNX) if sub-100ms OCR or curved probe-banner detection is needed.
  3. **Cohort isolation & database partitioning:** Add composite tenant/institution scoping on `Cohort` (`organization_id`) and partition the append-only `AuditEvent` table (`audit/models.py`) monthly by `created_at` in PostgreSQL.
