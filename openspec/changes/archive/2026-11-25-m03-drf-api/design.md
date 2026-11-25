# Design: Milestone M3 — DRF REST API, OpenAPI & Query-Count Hygiene

## Context

See `proposal.md` and `ADR-0007` / `ADR-0008` / `ADR-0009`.

## Goals / Non-Goals

**Goals:**
- Thin ViewSets delegating all state mutations and `AuditEvent` creation to explicit `services.py` functions (`scans/services.py`, `reviews/services.py`, `credentialing/services.py`).
- Strict `select_related` + `prefetch_related` on every list endpoint, proven with `django_assert_num_queries`.
- Clean OpenAPI schema (`drf-spectacular`) so `M6` can generate a strongly typed TypeScript client directly from `/api/schema/`.

**Non-Goals:**
- Binary file streaming/presigning (`M4`).

## Decisions

### 1. Endpoint Map
- `/api/scan-types/` (`ScanTypeViewSet`): `GET` for all authenticated roles; `POST/PATCH/PUT` restricted to `IsProgramDirector` (supports nested `threshold` and `rubric` upsert in `credentialing/services.py`, recording `threshold.updated`).
- `/api/credentialing/progress/` (`credentialing_progress_view`): returns per-`ScanType` counts (`confirmed_passing_count`, `pending_count`, `needs_work_count`, `required_reviewed_scans`, `is_illustrative_example`, `disclaimer_note`) in constant SQL queries. Directors can pass `?learner=<uuid>` or call `/api/credentialing/cohort-summary/`.
- `/api/clips/` (`ClipViewSet`):
  - `GET /api/clips/` & `GET /api/clips/<id>/` (with `django-filter` on `scan_type__code`, `redaction_status`, `pipeline_status`, `assigned_reviewer`)
  - `POST /api/clips/` (creates metadata record + runs `assign_least_loaded_reviewer` + logs `clip.uploaded`; `M4` extends this to accept `Multipart` MP4/DICOM files and enqueue Celery!)
  - `PUT /api/clips/<id>/redactions/` (`IsReviewerOrDirector` + object check; forbidden once confirmed unless Director reopens)
  - `POST /api/clips/<id>/confirm-redaction/` (`IsReviewerOrDirector` + object check)
  - `POST /api/clips/<id>/reassign/` (`IsProgramDirector`)
  - `POST /api/clips/<id>/review/` (`IsReviewerOrDirector` + object check)
  - `GET, POST /api/clips/<id>/feedback-notes/` (Learner allowed on own confirmed clip; Reviewer/Director on assigned/cohort clips)
- `/api/users/` & `/api/cohorts/`: `IsProgramDirector` management endpoints.
- `/api/audit-events/`: `IsProgramDirector` read-only ViewSet with `SearchFilter` + `DjangoFilterBackend`.

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_drf_api.py` covering `django_assert_num_queries` on `/api/clips/`, `/api/scan-types/`, and `/api/audit-events/`, redaction edit + confirmation workflow + learner 403 block, rubric review submission + credentialing progress increment, threaded timestamped feedback notes, director reassignment + audit search, and `/api/schema/` + `/api/docs/` generation (`test(m3): add failing drf api, workflow, openapi, and query-count tests`).
2. Implement serializers, services, ViewSets, and URL routes across `accounts`, `credentialing`, `scans`, `reviews`, and `audit`, verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m3): implement drf viewsets, services, openapi schema, and query optimizations`).
3. Write `learn/03-drf-api.md` and commit (`docs(learn): add lesson 03 drf serializers, viewsets, and n+1 prevention`).

## Risks / Trade-offs

- **[DRF action permission overrides]** → Remember that `@action(..., permission_classes=[...])` **replaces** the ViewSet's `permission_classes`! Every custom detail action on `ClipViewSet` must include `ClipObjectPermission` alongside `IsReviewerOrDirector` and fetch the clip via `self.get_object()` so `has_object_permission` runs (`ADR-0007`).
