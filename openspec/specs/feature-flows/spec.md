# feature-flows Specification

## Purpose
Deliver end-to-end user workflows across Learner credentialing & PDF export, Reviewer redaction sign-off & rubric scoring, and Program Director threshold configuration & audit search.

## Requirements

### Requirement: Authorized PDF logbook export with audit logging
`GET /api/credentialing/logbook.pdf` SHALL generate and stream a valid `application/pdf` document summarizing the Learner's per-`ScanType` progress and confirmed passing clips (including the non-clinical disclaimer), restrict Learners to their own logbook while allowing Program Directors `?learner=<uuid>`, and record a `logbook.exported` `AuditEvent`.

#### Scenario: Learner downloads own PDF logbook and cannot export another Learner's PDF
- **WHEN** Learner A requests `GET /api/credentialing/logbook.pdf` and then attempts `GET /api/credentialing/logbook.pdf?learner=<learner_b_uuid>`
- **THEN** the first request MUST return HTTP `200 OK` with `Content-Type: application/pdf` starting with `%PDF-` and record `logbook.exported`, while the second request MUST return HTTP `403 Forbidden`

### Requirement: End-to-end Vue workspaces for Learner, Reviewer, and Program Director
The Vue SPA SHALL render functional dashboards enabling Learners to view illustrative credentialing progress bars and upload clips, Reviewers to confirm redactions, submit rubric scores, and post timestamped feedback notes in `ClipDetailView`, and Program Directors to update thresholds and search `AuditEvent` records.

#### Scenario: Learner dashboard renders progress bars and Director console searches audit log
- **WHEN** `LearnerDashboardView` mounts with API progress data and `DirectorConsoleView` mounts with audit events
- **THEN** `LearnerDashboardView` MUST display progress counts and illustrative-example labels per `ScanType`, and `DirectorConsoleView` MUST display searchable `AuditEvent` entries and threshold update controls
