# drf-rest-api Specification

## Purpose
Provide ScanLog's complete REST API for clip management, human redaction confirmation, rubric scoring, timestamped feedback threads, credentialing progress tracking, cohort administration, and audit log search with OpenAPI documentation and $O(1)$ SQL query bounds.

## Requirements

### Requirement: Constant-query list endpoints (N+1 prevention)
List endpoints (`GET /api/clips/`, `GET /api/scan-types/`, and `GET /api/audit-events/`) MUST eagerly load related records via `select_related` and `prefetch_related` so SQL query count remains constant ($O(1)$) regardless of page item count.

#### Scenario: Listing 12 clips executes constant queries
- **WHEN** `GET /api/clips/` returns 12 clips each having redaction boxes, scan types, learners, reviewers, and reviews
- **THEN** the endpoint MUST execute at most 4 SQL queries (`COUNT` + `SELECT clips with joins` + `PREFETCH redaction_boxes`) and never scale linearly with clip count

### Requirement: Redaction adjustment and human confirmation workflow
Assigned Reviewers and Program Directors SHALL be able to update a Clip's `RedactionBox` list via `PUT /api/clips/<id>/redactions/` while quarantined and confirm redaction via `POST /api/clips/<id>/confirm-redaction/`, recording `redaction.updated` and `redaction.confirmed` `AuditEvent` entries; Learners MUST be forbidden from calling either endpoint.

#### Scenario: Reviewer confirms redaction and unlocks clip from quarantine
- **WHEN** the assigned Reviewer posts to `POST /api/clips/<id>/confirm-redaction/`
- **THEN** `clip.redaction_status` MUST transition to `"confirmed"`, `clip.redaction_confirmed_by` MUST be set to that Reviewer, and an `AuditEvent` with action `"redaction.confirmed"` MUST be created

#### Scenario: Learner attempt to confirm own clip redaction is rejected
- **WHEN** a Learner posts to `POST /api/clips/<id>/confirm-redaction/`
- **THEN** the API MUST respond with HTTP `403 Forbidden` and keep `clip.redaction_status == "quarantined"`

### Requirement: Rubric review submission and threaded timestamped feedback
Assigned Reviewers and Program Directors SHALL submit criterion scores via `POST /api/clips/<id>/review/`, validating criterion slugs against the Clip's `ScanType` `Rubric` and recording a `review.submitted` `AuditEvent`; authorized viewers SHALL list and create timestamped `FeedbackNote` threads via `/api/clips/<id>/feedback-notes/`.

#### Scenario: Submitting rubric review computes pass verdict and updates credentialing progress
- **WHEN** an assigned Reviewer submits passing criterion scores on a redaction-confirmed Clip via `POST /api/clips/<id>/review/` and the Learner queries `GET /api/credentialing/progress/`
- **THEN** the Learner's `confirmed_passing_count` for that `ScanType` MUST increment by `1`

### Requirement: Searchable Director-only Audit Log and OpenAPI Schema
`GET /api/audit-events/` MUST be accessible exclusively to Program Directors with filtering by `action` and `target_type` and search over `target_id` and `actor__username`, and `GET /api/schema/` + `GET /api/docs/` MUST serve a valid OpenAPI 3.0 specification.

#### Scenario: Non-director cannot read audit log
- **WHEN** a Learner or Reviewer requests `GET /api/audit-events/`
- **THEN** the API MUST respond with HTTP `403 Forbidden`
