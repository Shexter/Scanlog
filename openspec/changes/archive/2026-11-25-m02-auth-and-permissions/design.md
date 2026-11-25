# Design: Milestone M2 — Session+CSRF Auth, Roles & Object-Level Permissions

## Context

See `proposal.md` and `ADR-0002` / `ADR-0007` in `DECISIONS.md`.

## Goals / Non-Goals

**Goals:**
- Defense-in-depth isolation: **both** `visible_clips_for(user)` in `get_queryset()` (returning `404` without leaking existence on list/retrieve) **and** `ClipObjectPermission.has_object_permission` (returning `403` if any custom view ever fetches an object directly without `visible_clips_for`).
- Group-backed role checks (`user.groups.filter(name=role).exists() and user.role == role`) honoring the Master Prompt requirement (*"Django groups plus custom DRF permission classes, object-level checks"*).
- Explicit service functions (`audit/services.py`, `scans/services.py`).

**Non-Goals:**
- Presigned S3 URLs (`M4`) — in `M2`/`M3`, learner clip responses never include raw storage keys (`raw_key`/`redacted_key` are internal server fields).

## Decisions

### 1. Files Created / Modified
- `backend/audit/services.py`: `record_audit_event(actor, action, target_type, target_id, metadata=None, request=None)`.
- `backend/accounts/permissions.py`: `IsLearner`, `IsReviewer`, `IsProgramDirector`, `IsReviewerOrDirector`, `ClipObjectPermission`.
- `backend/accounts/serializers.py`: `LoginSerializer`, `UserMeSerializer`.
- `backend/accounts/views.py` & `backend/accounts/urls.py`: `csrf_token_view`, `login_view`, `logout_view`, `me_view`.
- `backend/scans/services.py`: `visible_clips_for(user)`, `assign_least_loaded_reviewer(clip)`.
- `backend/scans/serializers.py` & `backend/scans/views.py` & `backend/scans/urls.py`: `ClipViewSet` (`ReadOnlyModelViewSet` in M2, upgraded to full `ModelViewSet` + actions in M3/M4).
- `backend/config/urls.py`: mount `/api/auth/` and `/api/`.

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_auth_permissions.py` covering CSRF handshake & missing-CSRF rejection, login/logout/me, deactivated user revocation, role permission classes, least-loaded reviewer routing, and cross-learner / cross-reviewer IDOR HTTP + direct object permission tests (`test(m2): add failing session csrf auth, role, and object-level IDOR tests`).
2. Implement `audit/services.py`, `accounts/{permissions,serializers,views,urls}.py`, `scans/{services,serializers,views,urls}.py`, and `config/urls.py`, verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m2): implement session csrf auth, role permissions, and clip isolation`).
3. Write `learn/02-auth-and-permissions.md` and commit (`docs(learn): add lesson 02 session csrf auth and object permissions`).

## Risks / Trade-offs

- **[404 vs 403 on IDOR]** → Scoping `get_queryset()` via `visible_clips_for(user)` returns `404 Not Found` on `GET /api/clips/<other_uuid>/`, which is stronger than `403` because it does not confirm whether `<other_uuid>` exists. We ALSO unit-test `ClipObjectPermission().has_object_permission(...)` directly so both layers are proven in tests!
