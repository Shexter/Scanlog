# Proposal: Milestone M8 — End-to-End Feature Flows, PDF Logbook Export & Clinical Workspaces

## Why

With the backend REST/Celery/OCR pipeline (`M1`–`M5`), Vue shell (`M6`), and `<ClipViewer />` (`M7`) complete, ScanLog needs its PDF logbook export endpoint (`ADR-0010`) and complete interactive Vue workspaces for Learners, Reviewers, and Program Directors.

## What Changes

- Add `ADR-0010` to `DECISIONS.md` documenting pure-Python `ReportLab` PDF generation over `WeasyPrint` native dylibs.
- Add `GET /api/credentialing/logbook.pdf` (`backend/credentialing/pdf.py` + `views.py`) generating a downloadable PDF training logbook containing per-`ScanType` progress, confirmed passing scans, and the non-clinical disclaimer, enforcing learner isolation and recording `logbook.exported` `AuditEvent`s.
- Build full Vue 3 feature views:
  - `LearnerDashboardView.vue`: Credentialing progress bars (labeled as illustrative examples), PDF export download, multipart MP4/DICOM upload form, and personal clip list with pipeline telemetry.
  - `ReviewerQueueView.vue`: Assigned review queue filtered by quarantine / scoring status.
  - `ClipDetailView.vue`: Integrated `<ClipViewer />`, redaction save + human confirmation controls, dynamic `ScanType` rubric scoring form, timestamp-pinned threaded feedback notes, and Director reviewer reassignment.
  - `DirectorConsoleView.vue`: Configurable `ScanType` credentialing thresholds, cohort roster overview, and searchable/filterable `AuditEvent` log.
- Write backend (`backend/tests/test_pdf_export.py`) and frontend (`frontend/src/__tests__/feature-flows.spec.ts`) tests.
- Author `learn/08-feature-flows-end-to-end.md`.

## Non-goals

- Playwright browser E2E automation and deployment manifests (`M9`).

## Capabilities

### New Capabilities
- `feature-flows`: PDF training logbook export, Learner upload & progress dashboard, Reviewer quarantine/rubric workspace, and Program Director threshold & audit console.

### Modified Capabilities

## Impact

- `DECISIONS.md` (`ADR-0010`)
- `backend/credentialing/{pdf,views}.py`, `backend/config/api_urls.py`, `backend/tests/test_pdf_export.py`
- `frontend/src/api/{openapi.json,schema.d.ts,client.ts}`
- `frontend/src/views/{LearnerDashboardView,ReviewerQueueView,ClipDetailView,DirectorConsoleView}.vue`
- `frontend/src/__tests__/feature-flows.spec.ts`
- `learn/08-feature-flows-end-to-end.md`
