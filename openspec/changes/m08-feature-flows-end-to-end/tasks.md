# Tasks: Milestone M8 — Feature Flows End-to-End & PDF Logbook Export

## 1. TDD Red Phase (Failing PDF Export & Vue Feature Flow Tests)

- [x] 1.1 Write `backend/tests/test_pdf_export.py` and `frontend/src/__tests__/feature-flows.spec.ts` testing PDF export + learner isolation + audit event, Learner progress bars, ClipDetail redaction confirmation & rubric review submission, and Director audit search; confirm both `pytest` and `vitest run` fail, and commit (`test(m8): add failing pdf logbook export and vue feature-flow tests`)

## 2. TDD Green Phase (PDF Generator, Vue Workspaces & Design Detector)

- [ ] 2.1 Add `ADR-0010` in `DECISIONS.md`, implement `backend/credentialing/pdf.py` + `GET /api/credentialing/logbook.pdf`, run `make schema`, implement `LearnerDashboardView.vue`, `ReviewerQueueView.vue`, `ClipDetailView.vue`, and `DirectorConsoleView.vue`, run `impeccable detect --json frontend/src`, verify `make test`, `make lint`, `make typecheck`, and `cd frontend && npm run build` exit `0`, and commit (`feat(m8): implement pdf export, review workspace, progress dashboard, and audit ui`)

## 3. Learning Harness (Lesson 08)

- [ ] 3.1 Write `learn/08-feature-flows-end-to-end.md` (data fetching patterns in Vue vs `useEffect`/TanStack Query, multipart `FormData` + CSRF, Blob PDF downloads, verified `file:line` tour, traced Reviewer confirmation + rubric score flow, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 08 end-to-end vue and drf feature flows`)
