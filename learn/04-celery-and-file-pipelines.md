# Lesson 04: Celery Task Chains, S3 Presigned URLs & DICOM PS3.15 De-Identification

## 1. Concepts (Bridged from FastAPI `BackgroundTasks` & ETL Pipelines)

1. **Celery `chain()` + Redis vs FastAPI `BackgroundTasks` (`ADR-0003`)**
   - FastAPI's `BackgroundTasks` runs coroutines/functions inside the *same HTTP server process* right after sending the HTTP response—if Gunicorn recycles a worker or OOMs during `ffmpeg` transcoding, the job vanishes without retry or telemetry.
   - Celery pushes lightweight JSON messages (`clip_id: str`) onto Redis. Dedicated `celery_worker` containers pull tasks sequentially via `chain(s1, s2, s3, s4, s5)` (`backend/scans/tasks.py:206-215`), passing each stage's return value (`clip_id`) as the first argument to the next stage while recording per-step latency in `clip.pipeline_timings`.
2. **The `transaction.on_commit()` Race Condition (Classic Django + Celery Interview Question!)**
   - If you call `enqueue_deid_pipeline(str(clip.id))` inside an open `@transaction.atomic` block *before* PostgreSQL commits, Redis delivers the message in ~0.5ms and the Celery worker runs `Clip.objects.get(pk=clip_id)` **before the HTTP transaction commits**—crashing with `Clip.DoesNotExist`!
   - Scheduling via `transaction.on_commit(lambda: enqueue_deid_pipeline(clip_id_str))` (`backend/scans/services.py:107-111`) waits until PostgreSQL confirms the `COMMIT` before publishing to Redis.
3. **S3v4 Presigned URLs & Host-Header Signing (`ADR-0006`)**
   - AWS Signature v4 signs the `Host` HTTP header! Inside Docker Compose, Django uploads objects to `http://minio:9000`, whereas the user's browser loads URLs from `http://localhost:9000`. Signing against `AWS_S3_PUBLIC_ENDPOINT_URL` (`backend/scans/storage.py:97-105`) ensures the signed `Host` matches what the browser actually requests.
4. **NEMA DICOM PS3.15 Annex E: Blank (`Z`) vs Delete (`X`) vs Remap (`U`)**
   - Deleting mandatory Type 2 tags like `PatientName (0010,0010)` or `PatientID (0010,0020)` creates **malformed DICOM files** that PACS viewers reject! PS3.15 requires **blanking** Type 2 tags to `""` (`Z`), **deleting** Type 3 tags + private odd groups + `50xx`/`60xx` bitmap overlay planes (`X`), and **remapping** instance UIDs while preserving standard `1.2.840.10008.*` UIDs (`U`).

---

## 2. Code Tour (`file:line`)

1. `backend/scans/storage.py:93-109` — `generate_signed_read_url()` generates S3v4 presigned URLs (`USE_S3=True`) or HMAC `TimestampSigner` URLs (`USE_S3=False`) verified in `signed_local_media_view` (`lines 114-129`).
2. `backend/scans/services.py:164-205` — `build_clip_stream_urls()` enforces `ADR-0004`: Learners get `403 PermissionDenied` while `clip.is_quarantined`, Reviewers get both `redacted_url` and `raw_source_url` for box editing during quarantine, and every stream lookup appends `clip.viewed` to `AuditEvent`.
3. `backend/scans/dicom_scrub.py:68-126` — `scrub_dicom_bytes()` strips private tags, `50xx`/`60xx` curve/overlay groups (`lines 88-90`), Type 3 tags, blanks Type 2 tags, remaps UIDs (`lines 75-81`), syncs `file_meta.MediaStorageSOPInstanceUID` (`lines 117-118`), and sets `BurnedInAnnotation = "YES"` + `PatientIdentityRemoved = "NO"` until pixel redaction is confirmed.
4. `backend/scans/media.py:116-154` — `burn_redaction_boxes_mp4()` compiles normalized `[0, 1]` boxes into `ffmpeg`'s C-native `drawbox=...:color=black@1.0:t=fill` filter chain (`yuv420p`, `+faststart`).
5. `backend/scans/tasks.py:36-215` — All five idempotent `@shared_task` functions plus `enqueue_deid_pipeline()` and Celery Beat's `purge_confirmed_raw_media()` (`lines 218-233`, scheduled every 900s in `backend/config/settings.py:203-208`).

---

## 3. Trace a Pipeline: Multipart DICOM Upload → Quarantine → Confirmation → Beat Purge

Follow `backend/tests/test_pipeline_and_storage.py:162-250` & `253-288`:

1. Learner sends `POST /api/clips/` (`multipart/form-data`) with `cardiac_plax.dcm`.
2. `create_clip_submission()` (`scans/services.py:80-124`) creates the quarantined `Clip`, writes raw bytes to `quarantine/raw/<id>/upload.dcm`, auto-assigns the least-loaded Cohort Reviewer, and enqueues `enqueue_deid_pipeline(str(clip.id))`.
3. **`extract_frames` (`scans/tasks.py:36`)**: Decodes DICOM `pixel_array`, normalizes bit-depth/photometric color space (`dicom_scrub.py:157-187`), renders `quarantine/source/<id>.mp4` via `ffmpeg`, probes `width`/`height`/`frame_count`/`duration_ms`, and records `extract_ms`.
4. **`scrub_dicom_tags` (`scans/tasks.py:82`)**: Overwrites `quarantine/raw/<id>/upload.dcm` with PS3.15-scrubbed DICOM bytes (`dicom_tags_scrubbed = True`, `scrub_ms`).
5. **`detect_burned_in_text` (`scans/tasks.py:106`)**: Samples up to 5 keyframes, deletes any prior `source="ocr"` boxes (so task retries never duplicate boxes!), and inserts detected `RedactionBox` rows (`ocr_ms`).
6. **`apply_redaction` (`scans/tasks.py:151`)**: Runs `ffmpeg drawbox` over `quarantine/source/<id>.mp4` → `clean/redacted/<id>.mp4` (`redact_ms`).
7. **`await_human_confirmation` (`scans/tasks.py:191`)**: Computes `total_ms` and sets `pipeline_status = "awaiting_confirmation"` while `redaction_status` stays `"quarantined"`.
8. Reviewer inspects `GET /api/clips/<id>/stream/`, optionally adjusts boxes via `PUT /redactions/` (re-running `apply_redaction`), and calls `POST /confirm-redaction/`.
9. Celery Beat runs `purge_confirmed_raw_media()` (`scans/tasks.py:219`), deleting `quarantine/raw/` + `quarantine/source/` and stamping `raw_purged_at`.

---

## 4. Why It's Built This Way

- **Passing `clip_id: str` instead of pickled `Clip` instances**: Passing ORM objects over Celery serializes stale model state and requires unsafe `pickle` serialization (`CELERY_ACCEPT_CONTENT = ["json"]` in `settings.py:199` forbids `pickle` RCE!). Passing UUID strings ensures every stage reads fresh DB state.
- **Idempotent `detect_burned_in_text`**: Deleting existing `source="ocr"` boxes before `bulk_create` (`scans/tasks.py:122`) means retrying a failed pipeline never doubles up black boxes while preserving any `source="manual"` boxes drawn by a Reviewer.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Test expired local media signature rejection
In `backend/tests/test_pipeline_and_storage.py`, set `settings.PRESIGNED_URL_TTL_SECONDS = -1` right before `client.get(local_url)`. Verify `signed_local_media_view` rejects the expired URL with `403`.

<details>
<summary>Solution</summary>

`TimestampSigner.unsign(token, max_age=-1)` raises `SignatureExpired` (`scans/storage.py:121-124`), returning `403 Invalid or expired media signature`.
</details>

### Exercise 2: Break task idempotency and watch retries duplicate boxes
Imagine removing `clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).delete()` on `scans/tasks.py:122` and calling `detect_burned_in_text(str(clip.id))` twice. What happens?

<details>
<summary>Solution</summary>

Every retry appends duplicate `RedactionBox` rows for the exact same coordinates! (Spoiler: keep an eye out for `break-it/` in Milestone `M11`!)
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why do we wrap `enqueue_deid_pipeline` inside `transaction.on_commit(...)` when saving a new `Clip`?**
<details>
<summary>Answer</summary>

Because `@transaction.atomic` hasn't committed the `INSERT INTO scans_clip` yet when `Clip.objects.create()` returns! Publishing to Redis immediately lets a fast Celery worker query Postgres before commit and crash with `Clip.DoesNotExist`.
</details>

2. **Why must `SOPClassUID (0008,0016)` and `TransferSyntaxUID (0002,0010)` NOT be regenerated when scrubbing UIDs in DICOM PS3.15?**
<details>
<summary>Answer</summary>

UIDs under `1.2.840.10008.*` are NEMA standard dictionary identifiers defining *what kind of file and compression encoding* the DICOM uses (e.g. `UltrasoundImageStorage` and `ExplicitVRLittleEndian`), not instance-identifying PHI. Replacing them makes the DICOM unreadable by every decoder (`dicom_scrub.py:77-78`).
</details>

3. **Why does `scrub_dicom_bytes` delete group `60xx` tags in addition to private odd-numbered groups?**
<details>
<summary>Answer</summary>

DICOM groups `6000`–`601E` store 1-bit bitmap **Overlay Planes**. Legacy ultrasound carts sometimes render patient headers into `(6000,3000) OverlayData` instead of `PixelData`—leaving `60xx` intact leaks patient banners in viewers that composite overlay planes!
</details>

4. **Why do we pass `clip_id: str` between Celery tasks instead of passing the `Clip` model object or raw frame bytes?**
<details>
<summary>Answer</summary>

(1) Security & reliability: JSON task serialization avoids Python `pickle` remote-code-execution risks and avoids stale ORM state; (2) Broker health: stuffing megabytes of frame bytes into Redis broker payloads bloats memory and chokes throughput—large media belongs in S3/MinIO, with Redis carrying small pointer keys.
</details>

5. **Why does `BurnedInAnnotation (0028,0301)` stay `"YES"` and `PatientIdentityRemoved (0012,0062)` stay `"NO"` right after `scrub_dicom_tags` finishes?**
<details>
<summary>Answer</summary>

Under DICOM PS3.15 §E.1.1, ultrasound images frequently contain burned-in pixel PHI, so stripping metadata tags alone does **not** de-identify the image. Claiming `PatientIdentityRemoved = "YES"` before pixel redaction + human review is confirmed would falsely mark quarantined pixels as safe (`ADR-0004`).
</details>
