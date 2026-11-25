# Proposal: Milestone M2 — Session+CSRF Authentication, Roles, Object-Level Permissions & IDOR Tests

## Why

Before exposing ScanLog's full REST API (`M3`), we must enforce session + CSRF authentication (`ADR-0002`), role-based authorization (`learner`, `reviewer`, `program_director` via Django Groups), cohort-based least-loaded reviewer auto-assignment (`ADR-0007`), and defense-in-depth object-level permissions proving that neither Learners nor Reviewers can access another user's clips by guessing UUIDs.

## What Changes

- Add session + CSRF authentication endpoints under `/api/auth/`:
  - `GET /api/auth/csrf/` (issues `csrftoken` cookie and token payload)
  - `POST /api/auth/login/` (authenticates credentials, establishes `HttpOnly` session, records `user.authenticated` `AuditEvent`)
  - `POST /api/auth/logout/` (invalidates session)
  - `GET /api/auth/me/` (returns current user profile and active role/groups)
- Implement reusable DRF permission classes in `backend/accounts/permissions.py` (`IsLearner`, `IsReviewer`, `IsProgramDirector`, `IsReviewerOrDirector`, `ClipObjectPermission`).
- Implement `backend/audit/services.py` (`record_audit_event`) and `backend/scans/services.py` (`visible_clips_for`, `assign_least_loaded_reviewer`).
- Expose initial object-guarded `/api/clips/` and `/api/clips/<uuid:pk>/` view layer so HTTP IDOR isolation is proven end-to-end over real REST routes (expanded in `M3`).
- Write comprehensive pytest suite (`backend/tests/test_auth_permissions.py`) testing CSRF enforcement, login/logout/session revocation, role gates, least-loaded cohort routing, and cross-learner + cross-reviewer IDOR denial.
- Author `learn/02-auth-and-permissions.md`.

## Non-goals

- Full CRUD serializers, filtering, pagination, rubrics/reviews/audit ViewSets, and query-count assertions (`M3`).
- Presigned S3 upload/playback URLs (`M4`).

## Capabilities

### New Capabilities
- `auth-and-permissions`: Session + CSRF authentication handshake, Django Group role permissions, least-loaded cohort reviewer routing, and object-level IDOR isolation on clips.

### Modified Capabilities

## Impact

- `backend/accounts/{serializers,permissions,views,urls}.py`
- `backend/audit/services.py`
- `backend/scans/{services,serializers,views,urls}.py`
- `backend/config/urls.py`
- `backend/tests/test_auth_permissions.py`
- `learn/02-auth-and-permissions.md`
