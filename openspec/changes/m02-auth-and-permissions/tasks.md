# Tasks: Milestone M2 — Session+CSRF Auth, Roles & Object-Level Permissions

## 1. TDD Red Phase (Failing Auth, CSRF, Queue Routing & IDOR Tests)

- [x] 1.1 Write `backend/tests/test_auth_permissions.py` testing CSRF handshake/enforcement, login/me/logout + audit logging, role permission classes, least-loaded cohort reviewer auto-assignment, and cross-learner + cross-reviewer IDOR denial; confirm `pytest` fails as expected and commit (`test(m2): add failing session csrf auth, role, and object-level IDOR tests`)

## 2. TDD Green Phase (Auth Views, Permission Classes, Services & Clip Isolation)

- [ ] 2.1 Implement `backend/audit/services.py`, `backend/accounts/{permissions,serializers,views,urls}.py`, `backend/scans/{services,serializers,views,urls}.py`, and wire `/api/auth/` + `/api/` in `backend/config/urls.py`, verifying `make test`, `make lint`, and `make typecheck` exit `0`, then commit (`feat(m2): implement session csrf auth, role permissions, and clip isolation`)

## 3. Learning Harness (Lesson 02)

- [ ] 3.1 Write `learn/02-auth-and-permissions.md` (Session+CSRF vs JWT/FastAPI `Depends`, DRF `get_queryset` vs `has_object_permission` trap, verified `file:line` tour, traced CSRF login + IDOR rejection, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 02 session csrf auth and object permissions`)
