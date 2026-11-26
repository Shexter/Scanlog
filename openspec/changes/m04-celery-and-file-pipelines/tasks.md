# Tasks: Milestone M4 — Storage, Presigned URLs, DICOM Scrubbing & Celery Chain

## 1. TDD Red Phase (Failing Storage, DICOM Scrubbing & Celery Pipeline Tests)

- [x] 1.1 Write `backend/tests/test_pipeline_and_storage.py` covering S3v4 + HMAC expiring signed URLs, quarantine `/stream/` 403/200 enforcement, DICOM PS3.15 Annex E scrubbing (Type 2 blanking, private/overlay removal, UID regeneration), multipart MP4/DICOM upload through the 5-stage Celery chain, pixel blackout verification, and Celery Beat raw-media purge; confirm `pytest` fails and commit (`test(m4): add failing storage signing, dicom ps315 scrub, and celery chain tests`)

## 2. TDD Green Phase (Storage, DICOM Scrubber, FFmpeg Renderer, Celery Chain & Data Script)

- [x] 2.1 Implement `backend/scans/{storage,dicom_scrub,media,ocr,tasks}.py`, wire multipart upload + `/stream/` + `/api/media/signed/` + `CELERY_BEAT_SCHEDULE`, add `scripts/download_data.py`, verify `make test`, `make lint`, and `make typecheck` exit `0`, and commit (`feat(m4): implement s3 signed urls, dicom ps315 scrubber, and celery de-id chain`)

## 3. Learning Harness (Lesson 04)

- [ ] 3.1 Write `learn/04-celery-and-file-pipelines.md` (Celery `chain()` & idempotency vs FastAPI `BackgroundTasks`, presigned S3v4 URLs, DICOM PS3.15 scrubbing, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 04 celery chains, s3 signed urls, and dicom scrubbing`)
