# file-deid-pipeline Specification

## Purpose
Ingest MP4 and DICOM ultrasound files into private storage, scrub DICOM PS3.15 metadata tags, run the 5-step Celery pixel-redaction task chain, enforce quarantine signed-URL gates, and purge raw media after human confirmation.

## Requirements

### Requirement: Signed expiring playback URLs and Quarantine stream blocking
The system SHALL serve clip media exclusively via cryptographically signed, expiring URLs from `GET /api/clips/<id>/stream/`, blocking Learners with HTTP `403 Forbidden` while `clip.is_quarantined` is `True`, and logging a `clip.viewed` `AuditEvent` whenever a signed stream URL is issued.

#### Scenario: Learner is blocked from streaming own quarantined clip
- **WHEN** a Learner requests `GET /api/clips/<own_quarantined_clip_id>/stream/`
- **THEN** the API MUST respond HTTP `403 Forbidden` and issue zero media URLs

#### Scenario: Assigned Reviewer receives signed stream URL during quarantine and Learner receives signed URL after confirmation
- **WHEN** the assigned Reviewer requests `GET /api/clips/<id>/stream/` while quarantined, and later the Learner requests `GET /api/clips/<id>/stream/` after confirmation
- **THEN** both requests MUST return HTTP `200 OK` containing a time-limited signed URL (`expires_in == PRESIGNED_URL_TTL_SECONDS`) and record `clip.viewed` `AuditEvent` rows, while expired signatures MUST be rejected (`403 Forbidden`)

### Requirement: DICOM PS3.15 Basic Confidentiality Profile tag scrubbing
When a DICOM file is processed by `scrub_dicom_tags`, the system MUST blank Type 2 patient/study identifiers (`PatientName`, `PatientID`, `PatientBirthDate`, `PatientSex`, `AccessionNumber`, `ReferringPhysicianName`, `StudyID`, `StudyDate`, `StudyTime`), remove Type 3 institution/operator/device tags, private tags, and `50xx`/`60xx` curve/overlay groups, regenerate instance UIDs while preserving standard `1.2.840.10008.*` UIDs, and set `BurnedInAnnotation="YES"` + `PatientIdentityRemoved="NO"` until pixel redaction is human-confirmed.

#### Scenario: Uploaded DICOM containing patient name, MRN, private tags, and 60xx overlay is scrubbed
- **WHEN** `scrub_dicom_tags` processes a synthetic DICOM containing `PatientName`, `PatientID`, `InstitutionName`, private tag `(0009,1001)`, and overlay `(6000,3000)`
- **THEN** the scrubbed DICOM MUST have `PatientName == ""`, `PatientID == ""`, no `InstitutionName`, no private tags, no `6000` group tags, a regenerated `SOPInstanceUID` synced to `file_meta.MediaStorageSOPInstanceUID`, and `clip.dicom_tags_scrubbed == True`

### Requirement: Five-stage Celery de-identification chain and Celery Beat raw purge
Uploading a clip file MUST run the Celery task chain `extract_frames` → `scrub_dicom_tags` → `detect_burned_in_text` → `apply_redaction` → `await_human_confirmation`, recording millisecond timings per stage and transitioning `pipeline_status` to `"awaiting_confirmation"` while keeping `redaction_status == "quarantined"`, and Celery Beat's `purge_confirmed_raw_media` task MUST delete `raw_key` objects for confirmed clips and populate `raw_purged_at`.

#### Scenario: End-to-end MP4 and DICOM upload runs all five Celery stages and Beat purges raw file post-confirmation
- **WHEN** a Learner uploads a valid synthetic MP4 or DICOM via `POST /api/clips/` (with eager Celery execution in tests) and a Reviewer confirms redaction before `purge_confirmed_raw_media` runs
- **THEN** `clip.pipeline_timings` MUST record `extract_ms`, `scrub_ms`, `ocr_ms`, `redact_ms`, and `total_ms`, `clean/redacted/<id>.mp4` MUST exist with black boxes burned over `RedactionBox` coordinates, and `purge_confirmed_raw_media` MUST remove `quarantine/raw/...` and set `clip.raw_purged_at`
