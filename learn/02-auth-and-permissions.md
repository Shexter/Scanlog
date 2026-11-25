# Lesson 02: Session + CSRF Authentication, Django Groups & Object-Level Permissions

## 1. Concepts (Bridged from FastAPI `Depends()` & Entra ID RBAC)

1. **`SessionAuthentication` + `HttpOnly` Cookie + CSRF vs Bearer JWTs (`ADR-0002`)**
   - With JWTs in `localStorage`, any XSS payload can read `localStorage.getItem("token")` and exfiltrate credentials—and revoking a compromised or role-changed user requires server-side blocklists anyway.
   - With Django `SessionAuthentication`, the browser receives an `HttpOnly`, `SameSite=Lax` `sessionid` cookie (`JavaScript` cannot read `document.cookie` for `sessionid`!). Because browsers attach cookies automatically, state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) require a double-submit **CSRF token** (`X-CSRFToken` header matching the `csrftoken` cookie).
2. **The DRF Login-CSRF Nuance (Interview Gold!)**
   - DRF's `APIView.as_view()` wraps views with `csrf_exempt = True` so DRF's own `SessionAuthentication` can enforce CSRF—**but** `SessionAuthentication.authenticate()` returns `None` without checking CSRF when no `sessionid` cookie is present yet!
   - Therefore, on anonymous `POST /api/auth/login/`, we explicitly call `SessionAuthentication().enforce_csrf(request)` (`backend/accounts/views.py:50`) to prevent **Login-CSRF** attacks (where an attacker site forces a victim's browser to log into the attacker's account).
3. **Two-Layer Defense Against IDOR: `get_queryset()` AND `has_object_permission()`**
   - In FastAPI, you write `clip = await get_clip_for_user(db, clip_id, current_user)` inside one dependency.
   - In DRF, authorization splits into two hooks on `BasePermission`:
     - `has_permission(request, view)` runs **before** hitting the database (table/role gate).
     - `has_object_permission(request, view, obj)` runs **only when `view.get_object()` is called** (detail routes `GET/PATCH/DELETE /api/clips/<uuid>/`). It **never** runs on `list` (`GET /api/clips/`)!
   - Therefore, ScanLog scopes `get_queryset()` via `visible_clips_for(user)` (`backend/scans/services.py:11-32`) **AND** enforces `ClipObjectPermission.has_object_permission` (`backend/accounts/permissions.py:62-80`).

---

## 2. Code Tour (`file:line`)

1. `backend/accounts/views.py:32-36` — `csrf_token_view` uses `@ensure_csrf_cookie` + `get_token(request._request)` so the Vue SPA can bootstrap its CSRF token before login.
2. `backend/accounts/views.py:44-74` — `login_view` enforces CSRF (`line 50`), validates credentials, calls `django.contrib.auth.login()` (which rotates both the session key against session fixation **and** the CSRF secret!), and logs `user.authenticated` via `record_audit_event`.
3. `backend/accounts/permissions.py:15-49` — `_has_role_and_group` verifies `user.is_active`, `user.role`, **and** membership in the matching Django `Group` (`learner`, `reviewer`, `program_director`).
4. `backend/accounts/permissions.py:51-80` — `ClipObjectPermission` isolates Learners to `obj.learner_id == user.id` and Reviewers strictly to `obj.assigned_reviewer_id == user.id` (`ADR-0007`).
5. `backend/scans/services.py:11-32` — `visible_clips_for(user)` applies the exact same visibility boundary at the SQL `WHERE` clause level, returning `404 Not Found` (zero existence leak) if someone probes another user's UUID.
6. `backend/scans/services.py:35-63` — `assign_least_loaded_reviewer(clip)` uses conditional SQL aggregation `Count("assigned_clips", filter=Q(assigned_clips__review__isnull=True))` to pick the Reviewer in the Learner's Cohort with the smallest open queue in **one SQL query**.
7. `backend/tests/test_auth_permissions.py:20-69` — Notice `APIClient(enforce_csrf_checks=True)` (`line 22`)! By default, Django/DRF test clients skip CSRF for convenience; passing `enforce_csrf_checks=True` tests the real browser security boundary.

---

## 3. Trace a Request: Cross-User IDOR Probe (`GET /api/clips/<learner_b_uuid>/`)

Follow `backend/tests/test_auth_permissions.py:92-120`:

1. Learner A authenticates and sends `GET /api/clips/<clip_b.id>/`.
2. DRF `ClipViewSet.initial()` (`backend/scans/views.py:16-18`) runs `IsAuthenticated.has_permission()` → `True` and `ClipObjectPermission.has_permission()` → `True` (Learner A is an active authenticated user).
3. `RetrieveModelMixin.retrieve()` calls `self.get_object()`.
4. `get_object()` calls `self.get_queryset()`, which delegates to `visible_clips_for(learner_a)` (`backend/scans/views.py:20-24` → `scans/services.py:30`), generating `SELECT ... FROM scans_clip WHERE learner_id = <learner_a.id> AND id = <clip_b.id>`.
5. PostgreSQL/SQLite returns 0 rows → DRF raises `Http404` (`404 Not Found`), leaking **zero** confirmation that `clip_b.id` even exists.
6. Even if a developer wrote a custom view fetching `Clip.objects.get(pk=...)` without `visible_clips_for` and called `self.check_object_permissions(request, clip_b)`, `ClipObjectPermission.has_object_permission` (`accounts/permissions.py:75-78`) checks `obj.learner_id == user.id` (`False`) and returns `403 Forbidden`.

---

## 4. Why It's Built This Way

- **404 via `get_queryset()` + 403 via `has_object_permission()`**: Returning `404` on unauthorized UUID lookups prevents attackers from distinguishing existing vs non-existing clip IDs, while keeping `has_object_permission` protects custom `@action` endpoints from accidental full-table lookups.
- **SQL `Count(..., filter=Q(...))` for Queue Routing**: Computing open queue depth inside PostgreSQL (`scans/services.py:50-54`) avoids loading every reviewer's clip history into Python memory.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Test deactivated user session revocation
Write a test in `backend/tests/test_auth_permissions.py` where a logged-in Learner is marked `user.is_active = False; user.save()` mid-session (simulating a Program Director revoking access). Assert that their very next `GET /api/clips/` returns `403`.

<details>
<summary>Solution</summary>

Unlike a stateless 15-minute JWT that remains valid until expiry, `SessionAuthentication` loads the `User` row and checks `user.is_active` (and `_has_role_and_group` checks `user.is_active` at `accounts/permissions.py:16`), revoking access on the **very next HTTP request** (`ADR-0002`)!
</details>

### Exercise 2: Spot why CSRF rotates on `login()`
In `backend/tests/test_auth_permissions.py:59`, notice we fetched `rotated_csrf = client.get("/api/auth/csrf/").json()["csrfToken"]` after `POST /api/auth/login/`. Try passing the pre-login `csrf_token` into `POST /api/auth/logout/` instead—what happens and why?

<details>
<summary>Solution</summary>

`POST /api/auth/logout/` fails with `403 Forbidden`! `django.contrib.auth.login()` calls `rotate_token(request)` to prevent pre-authentication CSRF token fixation—meaning our Vue API client (`M6`) must refresh/read the updated `csrftoken` cookie after `login()`.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **In DRF, if you put ownership logic ONLY inside `has_object_permission()`, what bug happens on `GET /api/clips/`?**
<details>
<summary>Answer</summary>

Every user sees **every clip in the database** on the list endpoint! DRF never calls `has_object_permission()` on `list` actions because evaluating Python permissions row-by-row after fetching a table won't scale with pagination; list filtering **must** live in `get_queryset()`.
</details>

2. **Conversely, if you filter `get_queryset()` properly, why bother writing `has_object_permission()` at all?**
<details>
<summary>Answer</summary>

Defense-in-depth and HTTP method granularity: (1) `get_queryset()` filters *which* rows are visible, while `has_object_permission()` enforces *which HTTP verbs/actions* each role may perform on a visible row (e.g. Learners get `SAFE_METHODS` only on their own clip, whereas Reviewers/Directors can mutate review/redaction state); (2) if a custom view fetches an object outside `get_queryset()`, `check_object_permissions` still blocks IDOR.
</details>

3. **Why did `APIClient()` need `enforce_csrf_checks=True` in `test_auth_permissions.py`?**
<details>
<summary>Answer</summary>

Django's test `Client` and DRF's `APIClient` set `_dont_enforce_csrf_checks = True` by default so ordinary endpoint tests don't need a CSRF handshake. Passing `APIClient(enforce_csrf_checks=True)` disables that test shortcut so CSRF protection is genuinely exercised.
</details>

4. **How does `SessionAuthentication` + `HttpOnly` cookies compare to `localStorage` JWTs under XSS vs CSRF?**
<details>
<summary>Answer</summary>

`localStorage` JWTs are immune to classic form CSRF (since headers aren't auto-attached) but catastrophically vulnerable to token theft via XSS, and cannot be instantly revoked without server state. `HttpOnly` session cookies prevent JavaScript from reading the raw session ID (`document.cookie` omits `sessionid`), require explicit CSRF protection (`SameSite=Lax` + `X-CSRFToken`), and allow instant server-side revocation (`ADR-0002`).
</details>

5. **How many SQL queries does `assign_least_loaded_reviewer()` run to pick a Reviewer among 20 cohort reviewers?**
<details>
<summary>Answer</summary>

One `SELECT` query with `LEFT OUTER JOIN` + `COUNT(...) FILTER (WHERE ...)` (`backend/scans/services.py:48-56`), plus one `UPDATE` to save `assigned_reviewer` on the `Clip`—$O(1)$ queries regardless of reviewer count.
</details>
