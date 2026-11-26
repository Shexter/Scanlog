# Design: Milestone M4 — Storage, Presigned URLs, DICOM Scrubbing & Celery Chain

## Context

See `proposal.md`, `ADR-0003`, `ADR-0004`, `ADR-0006`, and `.scratch/scanlog/research/02-dicom-ps315.md`.

## Goals / Non-Goals

**Goals:**
- Identical storage & signing interface across S3/MinIO (`boto3` S3v4 presigned URLs) and local test/dev filesystem (`TimestampSigner` expiring URLs).
- Full DICOM PS3.15 Annex E scrubbing (`pydicom` 3.x `enforce_file_format=True`).
- Real `ffmpeg` MP4 generation & `drawbox` pixel burn-in so redacted videos are genuine browser-playable H.264 `.mp4` files (`yuv420p`, `movflags +faststart`).
- Idempotent 5-step Celery task chain passing only `str(clip.id)` between tasks.

**Non-Goals:**
- Full Tesseract OCR keyframe clustering & Faker benchmark (`M5` replaces `scans/ocr.py`'s placeholder hook with the full static-overlay Tesseract engine).

## Decisions

### 1. Storage Prefixes (`ADR-0004`)
- `quarantine/raw/<clip_id>/upload.<ext>` — initial uploaded file (scrubbed in-place immediately on DICOM ingest; purged by Celery Beat after human confirmation).
- `quarantine/source/<clip_id>.mp4` — normalized clean H.264 MP4 extracted from raw upload so Reviewer box edits (`PUT /api/clips/<id>/redactions/`) can re-burn `clean/redacted/<clip_id>.mp4` cleanly; also purged alongside `quarantine/raw/` after confirmation!
- `clean/redacted/<clip_id>.mp4` — redacted H.264 MP4 with all `RedactionBox` regions blacked out across every frame.

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_pipeline_and_storage.py` testing:
   - S3v4 presigned URL generation (`USE_S3=True`) + local `TimestampSigner` URL expiry rejection
   - Learner `403` on `/stream/` while quarantined vs Reviewer `200` + post-confirmation Learner `200` + `clip.viewed` audit
   - `scrub_dicom_bytes` stripping `PatientName`, `PatientID`, `InstitutionName`, private `(0009,1001)`, `6000` overlay plane, regenerating `SOPInstanceUID`, and flipping `BurnedInAnnotation`/`PatientIdentityRemoved`
   - Full multipart MP4 and DICOM `POST /api/clips/` triggering the 5-step Celery chain (`CELERY_TASK_ALWAYS_EAGER=True`), producing real redacted MP4 pixels (verified dark `[0,0,0]` inside the redacted region!), and `purge_confirmed_raw_media` deleting `quarantine/` objects post-confirmation (`test(m4): add failing storage signing, dicom ps315 scrub, and celery chain tests`).
2. Implement `scans/{storage,dicom_scrub,media,ocr,tasks}.py`, update `scans/{services,serializers,views}.py`, `config/{settings,api_urls}.py`, and `scripts/download_data.py`; verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m4): implement s3 signed urls, dicom ps315 scrubber, and celery de-id chain`).
3. Write `learn/04-celery-and-file-pipelines.md` and commit (`docs(learn): add lesson 04 celery chains, s3 signed urls, and dicom scrubbing`).

## Risks / Trade-offs

- **[H.264 YUV420p black level]** → H.264 `yuv420p` compression can round pure RGB `(0, 0, 0)` to luminance `0..6` on macroblock edges; tests assert mean pixel intensity `< 10` inside the redacted rectangle vs `> 100` in unredacted anatomy.
