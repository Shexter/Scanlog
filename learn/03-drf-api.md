# Lesson 03: Django REST Framework — Serializers, ViewSets, N+1 Prevention & OpenAPI

## 1. Concepts (Bridged from FastAPI + Pydantic + SQLAlchemy)

1. **DRF `Serializer` vs `pydantic.BaseModel`**
   - In FastAPI, you usually declare separate `ClipCreate` (input) and `ClipRead` (output) Pydantic classes.
   - In DRF, a `ModelSerializer` (`backend/scans/serializers.py:29-95`) inspects the Django `Model` to generate both input validation (`serializer.is_valid(raise_exception=True)`) and output representation (`serializer.data`), using `read_only_fields` to mark server-owned columns (`redaction_status`, `pipeline_status`, `assigned_reviewer`). When an action's input shape differs sharply from the model (like `ReviewSubmissionSerializer` in `backend/reviews/serializers.py:30-37`), write a dedicated `serializers.Serializer`—just like a request-specific Pydantic model!
2. **`ViewSet` + `DefaultRouter` vs `APIRouter` + Decorated Functions**
   - Registering `router.register("clips", ClipViewSet)` in `backend/config/api_urls.py:14` automatically binds standard REST routes (`GET/POST /api/clips/`, `GET /api/clips/<pk>/`).
   - Domain workflow transitions (`PUT /redactions/`, `POST /confirm-redaction/`, `POST /review/`, `POST /reassign/`, `GET|POST /feedback-notes/`) attach via `@action(detail=True, ...)` (`backend/scans/views.py:86-198`), while keeping business logic in thin explicit `services.py` functions (`ADR-0009`).
3. **`select_related` vs `prefetch_related` (How to Crush N+1 Queries)**
   - **`select_related("learner", "scan_type", "review")`** (`backend/scans/services.py:20-27`) performs a **SQL `LEFT OUTER JOIN`** inside the main query—use it for single-valued `ForeignKey` and `OneToOneField` relations (equivalent to SQLAlchemy `joinedload()`).
   - **`prefetch_related("redaction_boxes")`** (`scans/services.py:27`) executes **one separate `SELECT ... WHERE clip_id IN (...)` query** and joins rows in Python memory—use it for `ManyToManyField` and reverse-`ForeignKey` collections so you don't multiply row counts across Cartesian SQL joins (equivalent to SQLAlchemy `selectinload()`).

---

## 2. Code Tour (`file:line`)

1. `backend/config/api_urls.py:13-22` — Central `DefaultRouter` registering `clips`, `scan-types`, `users`, `cohorts`, and `audit-events` alongside `/api/credentialing/progress/`.
2. `backend/scans/services.py:18-39` — `visible_clips_for(user)` combines object-level visibility filtering with `select_related` + `prefetch_related` in one reusable QuerySet builder.
3. `backend/scans/views.py:86-158` — Notice every `@action(detail=True, ...)` explicitly includes `ClipObjectPermission` in `permission_classes` **and** fetches the clip via `self.get_object()`!
4. `backend/reviews/services.py:18-62` — `submit_clip_review()` validates submitted criterion slugs against `clip.scan_type.rubric.criteria`, upserts `Review` inside `@transaction.atomic`, and appends `review.submitted` to `AuditEvent`.
5. `backend/credentialing/services.py:19-78` — `compute_learner_progress()` computes `confirmed_passing_count`, `needs_work_count`, and `pending_count` across all active `ScanType`s in **one SQL query** using `Count("clips", filter=Q(...))`.
6. `backend/audit/views.py:15-24` — `AuditEventViewSet` pairs `IsProgramDirector` with `DjangoFilterBackend`, `SearchFilter`, and `select_related("actor")`.
7. `backend/tests/test_drf_api.py:27-57` — Uses `django_assert_max_num_queries(5)` across 12 clips (each with 2 redaction boxes + 1 review + learner + reviewer + scan type) to prove query count never grows with `N`.

---

## 3. Trace a Request: `POST /api/clips/<id>/review/`

Follow `backend/tests/test_drf_api.py:184-205`:

1. Reviewer sends `POST /api/clips/<id>/review/` with `{"scores": {"acquisition": 4, "interpretation": 4}, "overall_comment": "..."}`.
2. `ClipViewSet.submit_review` (`backend/scans/views.py:137-158`) runs `IsAuthenticated` + `IsReviewerOrDirector` (`has_permission`), then calls `self.get_object()` (`line 146`), which filters via `visible_clips_for(reviewer)` **and** runs `ClipObjectPermission.has_object_permission` (`assigned_reviewer_id == reviewer.id`).
3. `ReviewSubmissionSerializer` (`reviews/serializers.py:30-37`) validates that `scores` is a non-empty dict of `1..5` integers.
4. `submit_clip_review()` (`reviews/services.py:18-62`) verifies the submitted keys match `clip.scan_type.rubric.criteria` (`acquisition`, `interpretation`), calls `Review.objects.update_or_create(...)` (triggering `Review.evaluate_against_rubric()` → `average_score = 4.00`, `is_passing = True`), and writes an immutable `review.submitted` `AuditEvent` inside the same database transaction.
5. `ReviewSummarySerializer` returns HTTP `200 OK`, and the Learner's `GET /api/credentialing/progress/` immediately reflects `confirmed_passing_count == 1`.

---

## 4. Why It's Built This Way

- **Thin Views + Explicit `services.py` (`ADR-0009`)**: Putting multi-model transactions (saving `Review` + writing `AuditEvent`, or replacing `RedactionBox` rows + writing `AuditEvent`) inside `services.py` means Celery tasks, management commands, and DRF views share one tested code path without mocking HTTP `Request` objects.
- **Zero-Warning `drf-spectacular` Schema**: Every `@action` declares `@extend_schema(request=..., responses=...)` so `python manage.py spectacular --validate --fail-on-warn` passes with 0 warnings—guaranteeing our generated TypeScript client in `M6` has exact request/response types instead of `any`.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Witness an N+1 query explosion firsthand
In `backend/scans/services.py:27`, temporarily remove `.prefetch_related("redaction_boxes")` and run `cd backend && uv run pytest tests/test_drf_api.py -k n_plus_one`. How many queries execute for 12 clips?

<details>
<summary>Solution</summary>

`django_assert_max_num_queries(5)` immediately fails with **15 queries** (`3 + 12` extra `SELECT * FROM scans_redactionbox WHERE clip_id = ...` queries—one per clip in `ClipSerializer`)! Restore `.prefetch_related("redaction_boxes")` and it drops right back to 4 queries.
</details>

### Exercise 2: Spot the `@action(permission_classes=[...])` trap
Why does `confirm_redaction` in `backend/scans/views.py:111` list `[IsAuthenticated, IsReviewerOrDirector, ClipObjectPermission]` instead of just `[IsReviewerOrDirector]`?

<details>
<summary>Solution</summary>

Passing `permission_classes=[...]` to `@action` **completely overrides** `ClipViewSet.permission_classes` rather than appending to it! Omitting `ClipObjectPermission` would still be caught by `visible_clips_for` in `get_queryset()`, but including `ClipObjectPermission` preserves defense-in-depth if `get_queryset()` ever widens.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **When should you choose `select_related` vs `prefetch_related` in Django ORM?**
<details>
<summary>Answer</summary>

Use `select_related` for single-object relationships (`ForeignKey`, `OneToOneField`) where a SQL `JOIN` adds columns without duplicating parent rows. Use `prefetch_related` for multi-object relationships (`ManyToManyField`, reverse `ForeignKey` like `clip.redaction_boxes` or `note.replies`) so Django runs one `WHERE id IN (...)` query and stitches lists in Python without Cartesian row explosion.
</details>

2. **Without `select_related` or `prefetch_related`, how many SQL queries would `GET /api/clips/` execute for a page of 20 clips if each serializer reads `learner.username`, `scan_type.code`, `assigned_reviewer.username`, `review`, and `redaction_boxes`?**
<details>
<summary>Answer</summary>

`1` (`COUNT`) + `1` (`SELECT clips`) + `20 × 5` (`100` per-row lazy lookups) = **102 SQL queries** for a single 20-item page, vs **4 queries** with `select_related` + `prefetch_related`!
</details>

3. **How does `compute_learner_progress` avoid loading all of a Learner's clips into Python memory?**
<details>
<summary>Answer</summary>

It uses conditional SQL aggregation `ScanType.objects.annotate(confirmed_passing_count=Count("clips", filter=Q(...)))` (`credentialing/services.py:24-49`), letting PostgreSQL compute all three buckets (`confirmed_passing`, `needs_work`, `pending`) in a single grouped query.
</details>

4. **Why do we wrap multi-step service functions like `replace_redaction_boxes` and `submit_clip_review` in `@transaction.atomic`?**
<details>
<summary>Answer</summary>

By default, Django runs in `AUTOCOMMIT` mode (each `.save()`/`.delete()` commits immediately, unlike SQLAlchemy's default open transaction). Without `@transaction.atomic`, if `box.full_clean()` failed on box #3 after `clip.redaction_boxes.all().delete()`, boxes #1–2's predecessors would already be permanently deleted!
</details>

5. **What happens if a custom `@action(detail=True)` fetches `Clip.objects.get(pk=pk)` directly instead of calling `self.get_object()`?**
<details>
<summary>Answer</summary>

It bypasses **both** `self.get_queryset()` scoping AND `self.check_object_permissions(request, obj)` (`has_object_permission`), creating an Instant IDOR vulnerability! Always use `self.get_object()` on detail actions.
</details>
