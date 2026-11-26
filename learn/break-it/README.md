# Break-It Debugging Drills (`learn/break-it/`)

Reading clean code feels easy; **debugging code you didn't write under a failing test** is what proves real mastery of Django 5, DRF, Celery, and Vue 3.

This repository includes **6 local git branches** (`break-it/01-*` through `break-it/06-*`), branched directly off `main`. Each branch plants **one realistic production-style bug** alongside an automated test that exposes it.

---

## How to Run Each Drill

1. Make sure your working tree on `main` is clean (`git status`), then check out a drill branch:
   ```bash
   git checkout break-it/01-n-plus-one-clips
   ```
2. **Don't run `git show` or `git diff main`!** Treat it like a bug ticket on day 1 of a co-op: run the reproduction command listed below, read the failure output, trace the request/component flow using what you learned in `learn/00-*.md` … `learn/10-*.md`, and fix the root cause yourself.
3. Re-run `make test` to confirm the entire suite turns green.
4. Only peek at the **Hint** or **Root-Cause Fix** `<details>` dropdown if you get stuck for >10 minutes.
5. Reset and move to the next branch (`git reset --hard && git checkout main`).

---

## Branch 1: `break-it/01-n-plus-one-clips` (Django ORM Query Explosion)

- **Ticket Symptom:** *"Loading `/api/clips/` got noticeably slower as soon as cohorts hit 12+ clips, and CI's query-budget check is red."*
- **Reproduce:**
  ```bash
  git checkout break-it/01-n-plus-one-clips
  cd backend && uv run pytest tests/test_drf_api.py -k n_plus_one -v
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Trace `ClipViewSet.get_queryset()` (`backend/scans/views.py`) into `visible_clips_for()` (`backend/scans/services.py`), then inspect every relational field accessed inside `ClipSerializer` (`backend/scans/serializers.py`: `learner.username`, `scan_type.code`, `assigned_reviewer.username`, `review`, `redaction_boxes`).
</details>

<details>
<summary>Root-Cause Fix</summary>

`visible_clips_for()` in `backend/scans/services.py` returned `Clip.objects.all()` without eager loading, causing Django's lazy ORM to execute extra SQL `SELECT` queries per clip row inside `ClipSerializer`! Restore `.select_related("learner", "scan_type", "cohort", "assigned_reviewer", "review", "review__reviewer").prefetch_related("redaction_boxes")`.
</details>

---

## Branch 2: `break-it/02-missing-idor-permission` (Cross-User & Cross-Reviewer IDOR Hole)

- **Ticket Symptom:** *"Security audit failure: Learner B was able to fetch Learner A's clip metadata and Reviewer 2 accessed Reviewer 1's assigned clip via `/api/clips/<uuid>/`!"*
- **Reproduce:**
  ```bash
  git checkout break-it/02-missing-idor-permission
  cd backend && uv run pytest tests/test_auth_permissions.py -v
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Inspect `ClipViewSet` in `backend/scans/views.py`. Check **both** `permission_classes` and `get_queryset()`! Remember `ADR-0007` and Lesson 02/03: what happens on `retrieve` and `@action(detail=True)` when `get_queryset()` isn't scoped by role or `ClipObjectPermission` is missing?
</details>

<details>
<summary>Root-Cause Fix</summary>

`ClipViewSet` dropped `ClipObjectPermission` from `permission_classes` (and detail `@action`s) and changed `get_queryset()` to return unscoped `Clip.objects.all()` instead of `visible_clips_for(user)`. Restore `ClipObjectPermission` and `return visible_clips_for(user)` in `ClipViewSet.get_queryset()`.
</details>

---

## Branch 3: `break-it/03-non-idempotent-celery-ocr` (Duplicate Redaction Boxes on Task Retry)

- **Ticket Symptom:** *"Whenever a Celery worker restarts and re-runs `detect_burned_in_text`, reviewers see 2x or 3x stacked duplicate OCR boxes on the canvas!"*
- **Reproduce:**
  ```bash
  git checkout break-it/03-non-idempotent-celery-ocr
  cd backend && uv run pytest tests/test_ocr_and_eval.py -v
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Open `detect_burned_in_text` in `backend/scans/tasks.py`. What happens if `detect_burned_in_text(clip_id)` is executed twice for the same `clip_id` when the clip already has 1 `manual` box and 3 `ocr` boxes?
</details>

<details>
<summary>Root-Cause Fix</summary>

`detect_burned_in_text` appended `RedactionBox.objects.bulk_create(...)` without clearing prior automated OCR detections! Add `clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).delete()` immediately before `bulk_create(...)` so retries replace OCR boxes idempotently without touching Reviewer-authored `manual` boxes.
</details>

---

## Branch 4: `break-it/04-quarantine-playback-leak` (PHI Quarantine Bypass Before Human Confirmation)

- **Ticket Symptom:** *"Privacy regression (`ADR-0004`): A Learner called `GET /api/clips/<id>/stream/` right after OCR finished—before any Reviewer confirmed redaction—and received a working video playback URL!"*
- **Reproduce:**
  ```bash
  git checkout break-it/04-quarantine-playback-leak
  cd backend && uv run pytest tests/test_pipeline_and_storage.py -k quarantine -v
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Inspect `build_clip_stream_urls` in `backend/scans/services.py`. Check the condition gating `redacted_url` when `viewer` is a Learner vs a Reviewer/Director!
</details>

<details>
<summary>Root-Cause Fix</summary>

`build_clip_stream_urls` (`backend/scans/services.py:176-216`) issued `redacted_url` as soon as `object_exists(clip.redacted_key)` became `True` after Stage 4 (`apply_redaction`), dropping the quarantine guard! Restore:
```python
if clip.is_quarantined and viewer.has_role_group(User.Role.LEARNER):
    raise PermissionDenied("Clip is quarantined pending human redaction confirmation.")
```
so Learners are strictly rejected with HTTP `403` until a Reviewer or Program Director confirms redaction.
</details>

---

## Branch 5: `break-it/05-pinia-destructured-reactivity` (Frozen Topbar After Login)

- **Ticket Symptom:** *"After signing in, the top navigation bar stays blank (no 'My Logbook' / 'Sign out' button) until the user manually hits F5 browser refresh!"*
- **Reproduce:**
  ```bash
  git checkout break-it/05-pinia-destructured-reactivity
  cd frontend && npx vitest run src/__tests__/App.spec.ts
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Open `frontend/src/components/AppLayout.vue` and look at lines 6–10 where `useAuthStore()` is consumed. Think back to Lesson 06: how does Pinia differ from React's `const { user } = useAuthContext()`?
</details>

<details>
<summary>Root-Cause Fix</summary>

`AppLayout.vue` used plain JavaScript object destructuring (`const { user, isAuthenticated, ... } = authStore;`), which unwraps Vue `ref`/`computed` properties once at component mount (`null` / `false`) and severs reactivity! Wrap the store in `storeToRefs(authStore)`:
```ts
const { user, isAuthenticated, isLearner, isReviewer, isProgramDirector } =
  storeToRefs(authStore);
```
</details>

---

## Branch 6: `break-it/06-stale-vue-props-snapshot` (`<script setup>` Runs Once Trap)

- **Ticket Symptom:** *"When switching between clips or adding a redaction box in `<ClipViewer />`, the box list badge stays stuck at the initial count!"*
- **Reproduce:**
  ```bash
  git checkout break-it/06-stale-vue-props-snapshot
  cd frontend && npx vitest run src/__tests__/ClipViewer.spec.ts
  ```

<details>
<summary>Hint 1 (Where to look)</summary>

Open `frontend/src/components/ClipViewer.vue` and search for where `boxes` is read for rendering and counting. Remember Lesson 06/07: unlike a React function component that re-executes top-to-bottom on every prop change, how many times does `<script setup>` execute?
</details>

<details>
<summary>Root-Cause Fix</summary>

 someone wrote `const snapshotBoxes = [...props.boxes];` at the top level of `<script setup>` and bound the template/canvas to `snapshotBoxes`! Because `<script setup>` executes **only once on mount**, `snapshotBoxes` never updated when parent props changed via `setProps` / `v-model:boxes`. Read `props.boxes` directly (or via `computed(() => props.boxes)`) so Vue's reactive proxy tracks updates automatically.
</details>
