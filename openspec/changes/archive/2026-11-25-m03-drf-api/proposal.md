# Proposal: Milestone M3 — DRF REST API, Filtering, Pagination, OpenAPI & Query-Count Hygiene

## Why

With domain models (`M1`) and role/object permissions (`M2`) in place, ScanLog needs its complete synchronous REST surface across clips, redactions, QA reviews, timestamped feedback notes, scan types/rubrics/credentialing progress, cohorts, and the director audit log—all documented via OpenAPI (`/api/docs/`) and verified free of N+1 query regressions (`ADR-0007`, `ADR-0008`, `ADR-0009`).

## What Changes

- Expand `scans` API (`/api/clips/`):
  - Filtering (`scan_type`, `redaction_status`, `pipeline_status`, `assigned_reviewer`), search, ordering, pagination, and eager-loaded `redaction_boxes` + `review`.
  - Custom actions: `PUT /api/clips/<id>/redactions/` (replace boxes), `POST /api/clips/<id>/confirm-redaction/` (human confirmation), `POST /api/clips/<id>/reassign/` (Program Director reviewer reassignment), `POST /api/clips/<id>/review/` (Reviewer rubric score submission), and `GET/POST /api/clips/<id>/feedback-notes/` (threaded timestamped comments).
- Add `credentialing` API (`/api/scan-types/` and `/api/credentialing/progress/`):
  - Read `ScanType`s with nested `Rubric` + `RubricCriterion` + `CredentialingThreshold`; Program Director write operations for rubrics and thresholds (audited via `threshold.updated`).
  - SQL-aggregated per-`ScanType` credentialing progress endpoint for Learners (and cohort/learner lookup for Program Directors).
- Add Program Director management ViewSets: `/api/users/`, `/api/cohorts/`, and `/api/audit-events/` (searchable/filterable read-only audit log).
- Verify `/api/schema/` and `/api/docs/` produce a valid OpenAPI 3.0 specification without warnings.
- Write `backend/tests/test_drf_api.py` including `django_assert_num_queries` N+1 bounds across list endpoints.
- Author `learn/03-drf-api.md`.

## Non-goals

- Binary file upload to MinIO/S3, presigned GET/PUT URLs, `pydicom` scrubbing, and Celery task chains (`M4`).
- PDF logbook generation (`M8`).

## Capabilities

### New Capabilities
- `drf-rest-api`: Full REST serializers, ViewSets, workflow actions (redaction confirmation, rubric review, feedback notes, reviewer reassignment), credentialing progress aggregation, audit search, OpenAPI docs, and $O(1)$ query-count guarantees.

### Modified Capabilities

## Impact

- `backend/accounts/{serializers,views,urls}.py`
- `backend/credentialing/{serializers,services,views,urls}.py`
- `backend/scans/{serializers,services,views,urls}.py`
- `backend/reviews/{serializers,services}.py`
- `backend/audit/{serializers,views,urls}.py`
- `backend/config/urls.py`
- `backend/tests/test_drf_api.py`
- `learn/03-drf-api.md`
