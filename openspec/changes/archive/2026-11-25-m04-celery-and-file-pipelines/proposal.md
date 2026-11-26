# Proposal: Milestone M4 — S3/MinIO Storage, Signed URLs, DICOM PS3.15 Scrubbing & Celery Pipeline

## Why

ScanLog's signature capability is ingesting MP4 cine loops and DICOM ultrasound files into private S3-compatible storage (`ADR-0006`), asynchronously stripping DICOM metadata PHI + rendering black-box pixel redactions via a 5-stage Celery task chain (`ADR-0003`), holding clips in quarantine until human confirmation (`ADR-0004`), serving media exclusively through time-limited signed URLs, and periodically purging raw unredacted files via Celery Beat.

## What Changes

- Add `backend/scans/storage.py` providing unified private object storage (`boto3` S3v4 presigned URLs when `USE_S3=True`; HMAC `TimestampSigner` expiring URLs when `USE_S3=False`) plus signed local media delivery endpoint `GET /api/media/signed/` for local dev/tests.
- Add `GET /api/clips/<id>/stream/` enforcing quarantine rules (`ADR-0004`): Learners receive `403 Forbidden` while `quarantined` and receive only the redacted signed URL once `confirmed` (recording `clip.viewed`); assigned Reviewers/Directors receive short-lived signed URLs for redaction review.
- Add `backend/scans/dicom_scrub.py` implementing NEMA DICOM PS3.15 Annex E Basic Confidentiality Profile tag blanking (`Z`), deletion (`X`), private & `50xx`/`60xx` overlay removal, non-standard UID regeneration (`U`), and two-stage `BurnedInAnnotation` / `PatientIdentityRemoved` tags.
- Add `backend/scans/media.py` (`ffmpeg` + Pillow/NumPy frame extraction for MP4 & DICOM, plus `ffmpeg drawbox` pixel redaction rendering).
- Add `backend/scans/tasks.py` implementing the 5-stage Celery chain (`extract_frames` → `scrub_dicom_tags` → `detect_burned_in_text` → `apply_redaction` → `await_human_confirmation`) with per-step timing telemetry (`pipeline_timings`), failure capture (`pipeline_error`), and Celery Beat periodic task `purge_confirmed_raw_media` configured in `CELERY_BEAT_SCHEDULE`.
- Upgrade `POST /api/clips/` to accept multipart `file` uploads (`.mp4` or `.dcm`) and trigger the Celery de-identification chain.
- Add `scripts/download_data.py` downloading pinned, checksummed open-licensed samples documented in `DATA_SOURCES.md`.
- Author `learn/04-celery-and-file-pipelines.md`.

## Non-goals

- Tesseract keyframe clustering OCR logic and synthetic Faker evaluation harness (`M5` — `detect_burned_in_text` delegates to `scans/ocr.py`, whose full static-overlay Tesseract engine and benchmark land in `M5`).

## Capabilities

### New Capabilities
- `file-deid-pipeline`: Multipart MP4/DICOM upload, private S3/signed expiring playback URLs, quarantine stream enforcement, DICOM PS3.15 metadata scrubbing, 5-stage Celery de-identification chain, and Celery Beat raw-media retention purge.

### Modified Capabilities

## Impact

- `backend/config/settings.py` (`CELERY_BEAT_SCHEDULE`), `backend/config/api_urls.py`
- `backend/scans/{storage,dicom_scrub,media,ocr,tasks,services,serializers,views}.py`
- `scripts/download_data.py`
- `backend/tests/test_pipeline_and_storage.py`
- `learn/04-celery-and-file-pipelines.md`
