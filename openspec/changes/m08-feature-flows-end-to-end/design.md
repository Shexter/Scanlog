# Design: Milestone M8 — Feature Flows End-to-End & PDF Logbook Export

## Context

See `proposal.md`, `ADR-0004`, `ADR-0008`, and `impeccable` Operate surface standards.

## Goals / Non-Goals

**Goals:**
- Portable `application/pdf` logbook export using `ReportLab` (`ADR-0010`) with zero external C dylib runtime failures on macOS arm64 or Linux containers.
- Cohesive Operate UI across all 4 workspace views (`LearnerDashboardView`, `ReviewerQueueView`, `ClipDetailView`, `DirectorConsoleView`) verified with `impeccable detect --json frontend/src`.

**Non-Goals:**
- Headless Chromium E2E tests (`M9`).

## Decisions

### 1. ReportLab Table Layout (`backend/credentialing/pdf.py`)
`render_learner_logbook_pdf(learner)` uses `reportlab.platypus` (`SimpleDocTemplate`, `Paragraph`, `Table`, `TableStyle`) to produce a clean multi-section clinical logbook PDF into `io.BytesIO`, returned with `Content-Disposition: attachment; filename="scanlog-<username>.pdf"`.

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_pdf_export.py` and `frontend/src/__tests__/feature-flows.spec.ts` testing PDF generation + cross-learner `403` + `logbook.exported` audit, Learner progress rendering, ClipDetail redaction confirmation + rubric submission, and Director audit search (`test(m8): add failing pdf logbook export and vue feature-flow tests`).
2. Implement `ADR-0010`, `backend/credentialing/pdf.py`, `/api/credentialing/logbook.pdf`, regenerate `make schema`, implement all 4 Vue workspace views, run `impeccable detect --json frontend/src`, verify `make test`, `make lint`, `make typecheck`, and `npm run build` exit `0`, and commit (`feat(m8): implement pdf export, review workspace, progress dashboard, and audit ui`).
3. Write `learn/08-feature-flows-end-to-end.md` and commit (`docs(learn): add lesson 08 end-to-end vue and drf feature flows`).

## Risks / Trade-offs

- **[Blob download with Session Cookies]** → Because `/api/credentialing/logbook.pdf` uses `HttpOnly` session cookies (`SameSite=Lax`), an ordinary `<a href="/api/credentialing/logbook.pdf" download>` or `fetch(..., { credentials: "include" }) -> URL.createObjectURL(blob)` works seamlessly without putting tokens in query strings!
