# Lesson 08: End-to-End Feature Flows — Async Data Loading, Multipart Uploads & PDF Export

## 1. Concepts (Bridged from React `useEffect`, TanStack Query & Multipart Forms)

1. **`onMounted` + `Promise.all` Data Loading vs React `useEffect`**
   - In React, `useEffect(() => { fetchData(); }, [])` runs twice in `<StrictMode>` and requires careful stale-closure or abort cleanup.
   - In Vue 3, `onMounted(() => { void refreshDashboard(); })` (`frontend/src/views/LearnerDashboardView.vue:85-87`) runs once after mount, and `Promise.all([api.getCredentialingProgress(), api.listScanTypes(), api.listClips()])` (`lines 28-32`) fetches independent slices in parallel.
2. **Multipart `FormData` + Browser `Content-Type` Boundary Rule**
   - Notice in `frontend/src/api/client.ts:81-86`: `apiRequest` sets `Content-Type: application/json` **only when `typeof init.body === "string"`**!
   - When `LearnerDashboardView` passes a `FormData` instance (`views/LearnerDashboardView.vue:61-66`), leaving `Content-Type` unset lets the browser generate `multipart/form-data; boundary=----WebKitFormBoundary...` automatically while `apiRequest` still attaches `X-CSRFToken` and `credentials: "include"`.
3. **Cookie-Authenticated Binary Downloads (`/api/credentialing/logbook.pdf`, `ADR-0010`)**
   - With `localStorage` JWTs, `<a href="/api/credentialing/logbook.pdf">` fails (`401`) because `<a>` tags cannot attach custom `Authorization` headers—forcing developers into `fetch -> Blob -> createObjectURL` workarounds or insecure `?token=...` query params.
   - With `SameSite=Lax` `HttpOnly` session cookies (`ADR-0002`), `<a :href="api.logbookPdfUrl()">` (`LearnerDashboardView.vue:101-106`) carries the session cookie natively on top-level GET navigation, enforcing server-side RBAC and recording `logbook.exported` in `AuditEvent` (`backend/credentialing/views.py:100-121`).

---

## 2. Code Tour (`file:line`)

1. `DECISIONS.md` (`ADR-0010`) & `backend/credentialing/pdf.py:19-128` — Pure-Python `ReportLab` generator rendering per-`ScanType` progress and confirmed-clip tables into `%PDF-1.4` bytes in `<15 ms`.
2. `backend/credentialing/views.py:94-121` — `credentialing_logbook_pdf_view` enforces learner self-isolation (allowing `?learner=<uuid>` only for Program Directors) and logs `logbook.exported`.
3. `frontend/src/views/LearnerDashboardView.vue:116-158` — Accessible `<div role="progressbar" :aria-valuenow="...">` credentialing progress bars clearly labeled as illustrative training examples.
4. `frontend/src/views/ReviewerQueueView.vue:10-18` — Computed client filter (`quarantined` | `unscored` | `all`) over the Reviewer's isolated queue.
5. `frontend/src/views/ClipDetailView.vue:47-61` & `135-166` — Selects `raw_source_url` for Reviewers editing quarantined boxes vs `redacted_url` post-confirmation, auto-saving dirty box edits before calling `POST /confirm-redaction/`.
6. `frontend/src/views/ClipDetailView.vue:300-335` & `346-399` — Dynamic `v-for="crit in rubricCriteria"` 1–5 rubric form (`v-model.number="scores[crit.slug]"`) and timestamp-anchored threaded `FeedbackNote` composer.
7. `frontend/src/views/DirectorConsoleView.vue:132-190` — Searchable, action-filterable `AuditEvent` table alongside inline `ScanType` threshold editors.

---

## 3. Trace a Flow: Reviewer Adjusts Boxes → Confirms Redaction → Submits Rubric Score

Follow `frontend/src/views/ClipDetailView.vue:135-182`:

1. Reviewer opens `/clips/<id>` from `ReviewerQueueView`. `loadWorkspace()` (`line 71`) fetches clip metadata, short-lived stream URLs (`GET /api/clips/<id>/stream/`), scan-type rubric criteria, and feedback notes.
2. Reviewer drags/deletes a box on `<ClipViewer />`, emitting `@update:boxes="onBoxesUpdate"`, setting `boxesDirty = true`.
3. Reviewer clicks **Confirm Redaction** (`handleConfirmRedaction`, `line 146`):
   - Because `boxesDirty.value` is `true`, it first awaits `PUT /api/clips/<id>/redactions/` (which replaces boxes in Postgres, re-burns `clean/redacted/<id>.mp4` via `ffmpeg`, and logs `redaction.updated`).
   - Next it awaits `POST /api/clips/<id>/confirm-redaction/` (flipping `redaction_status = "confirmed"`, unlocking learner playback, and logging `redaction.confirmed`).
4. Reviewer selects `1..5` scores per criterion (`v-model.number` coerces `<select>` string values into JSON integers!) and submits `handleSubmitReview()` → `POST /api/clips/<id>/review/`, updating the Learner's credentialing progress bar immediately.

---

## 4. Why It's Built This Way

- **`v-model.number` Modifier**: HTML `<select>` and `<input type="number">` emit string DOM values (`"4"`). Adding Vue's `.number` modifier (`ClipDetailView.vue:308`, `DirectorConsoleView.vue:96`) coerces values with `parseFloat` automatically so DRF `IntegerField` receives real numbers!

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: What happens if you force `Content-Type: multipart/form-data` manually on `fetch`?
Check `frontend/src/api/client.ts:81-86`. Why would manually setting `headers.set("Content-Type", "multipart/form-data")` break `api.uploadClip(formData)`?

<details>
<summary>Solution</summary>

Without the `boundary=...` parameter that the browser generates when serializing `FormData`, Django's `MultiPartParser` cannot locate part delimiters and rejects the upload with `400 Multipart form parse error`!
</details>

### Exercise 2: Test `flushPromises()` in `@vue/test-utils`
Look at `frontend/src/__tests__/feature-flows.spec.ts:80`. Remove `await flushPromises()` after `mount(LearnerDashboardView)`—why does the assertion fail?

<details>
<summary>Solution</summary>

`onMounted()` kicks off asynchronous `Promise.all([fetch(...)])` calls; immediately after `mount()`, `loading.value` is still `true` and the skeleton loader is rendered until `await flushPromises()` drains resolved Promise microtasks and flushes Vue's DOM update queue.
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why did we choose `ReportLab` over `WeasyPrint` for `/api/credentialing/logbook.pdf` (`ADR-0010`)?**
<details>
<summary>Answer</summary>

`WeasyPrint` requires system `cairo`/`pango`/`gobject` shared C libraries via `cffi` (which frequently fail to `dlopen` in macOS Apple Silicon `uv` virtualenvs and add ~180 MB to slim Docker images), whereas `ReportLab` ships self-contained wheels generating structured tables in `<15 ms` identically across macOS, Docker, and CI.
</details>

2. **Why must `apiRequest` omit setting `Content-Type` when `init.body` is a `FormData` object?**
<details>
<summary>Answer</summary>

The browser's Fetch implementation must generate the unique `multipart/form-data; boundary=...` header matching the encoded payload body; overriding `Content-Type` strips the `boundary` token and breaks server multipart parsing.
</details>

3. **How does `v-model.number` prevent a subtle DRF validation bug in `ClipDetailView.vue`?**
<details>
<summary>Answer</summary>

HTML `<select>` elements expose string `.value`s (`"4"`). Without `.number`, `scores` would serialize strings or require manual `Number(...)` conversion; `v-model.number` keeps reactive state typed as `number` matching `ReviewSubmissionSerializer`.
</details>

4. **Why does `handleConfirmRedaction` check `if (boxesDirty.value)` and call `updateRedactions` before `confirmRedaction`?**
<details>
<summary>Answer</summary>

Once `confirmRedaction` marks `redaction_status = "confirmed"`, `replace_redaction_boxes` locks further Reviewer edits (`ADR-0004`) and Celery Beat becomes eligible to purge `quarantine/source/<id>.mp4`. Saving dirty box edits *first* ensures `clean/redacted/<id>.mp4` has the Reviewer's final boxes burned in before lock-in.
</details>

5. **How does Session + Cookie auth simplify downloading `/api/credentialing/logbook.pdf` compared to `localStorage` Bearer tokens?**
<details>
<summary>Answer</summary>

Standard browser `<a href="/api/credentialing/logbook.pdf">` GET navigation automatically includes `SameSite=Lax` `HttpOnly` session cookies—avoiding insecure `?token=` URL leaks (which end up in server access logs and browser history) or memory-heavy `Blob` buffering.
</details>
