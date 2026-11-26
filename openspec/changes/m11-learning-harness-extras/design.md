# Design: Milestone M11 — Learning Harness Extras

## Context

`main` must stay 100% green (`make test`, `make test-e2e`, `make lint`, `make typecheck`), while `git branch --list 'break-it/*'` provides 6 standalone debugging drills branched off the final `main` commit.

## Decisions

### 1. Archive on `main` Before Creating `break-it/*` Branches
Archiving `m11-learning-harness-extras` on `main` **before** branching `break-it/01-*` … `break-it/06-*` ensures every `break-it/*` branch already contains `learn/break-it/README.md` and `learn/interview.md` so a learner checking out `git checkout break-it/01-n-plus-one-clips` still has the full instructions and hint sheet right in their working tree!

### 2. Six Realistic Planted Bugs Across Django, Celery & Vue
1. `break-it/01-n-plus-one-clips` — ORM N+1 regression in `visible_clips_for` (`backend/scans/services.py`) caught by `django_assert_max_num_queries`.
2. `break-it/02-missing-idor-permission` — Object-level IDOR hole in `ClipViewSet` (`backend/scans/views.py`) allowing cross-learner/cross-reviewer UUID reads, caught by `tests/test_auth_permissions.py`.
3. `break-it/03-non-idempotent-celery-ocr` — Missing OCR `RedactionBox` cleanup on Celery retry in `detect_burned_in_text` (`backend/scans/tasks.py`), caught by retry idempotency test in `tests/test_ocr_and_eval.py`.
4. `break-it/04-quarantine-playback-leak` — Prematurely issuing presigned stream URLs to Learners while `clip.is_quarantined` in `build_clip_stream_urls` (`backend/scans/services.py`), caught by `tests/test_pipeline_and_storage.py`.
5. `break-it/05-pinia-destructured-reactivity` — Plain JS destructuring of `useAuthStore()` in `AppLayout.vue` instead of `storeToRefs(authStore)`, caught by reactive sign-in test in `frontend/src/__tests__/App.spec.ts`.
6. `break-it/06-stale-vue-props-snapshot` — Copying `const initialBoxes = [...props.boxes]` once in `<script setup>` of `ClipViewer.vue` instead of reading `props.boxes` reactively, caught by `ClipViewer.spec.ts`.
