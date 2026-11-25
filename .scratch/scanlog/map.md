# Chart ScanLog architecture, data provenance, and OpenSpec milestone route

Label: wayfinder:map

## Destination

All cross-cutting domain terms (`CONTEXT.md`), core architecture trade-offs (`DECISIONS.md`), public ultrasound dataset provenance (`DATA_SOURCES.md`), and DICOM/OCR de-identification standards are verified and locked so OpenSpec milestone changes (`m00` through `m11`) execute cleanly with strict TDD red→green history and `learn/` lessons.

## Notes

- Skills active: `wayfinder`, `grilling`, `domain-modeling`, `research`, `openspec-propose` / `openspec-apply-change` / `openspec-archive-change`, and `ponytail`.
- Tracker: local Markdown under `.scratch/scanlog/` (`docs/agents/issue-tracker.md`).
- Accepted human decisions (25 Nov 2026):
  - **Auth (`ADR-0002`):** Django Session Auth + HttpOnly cookie + CSRF.
  - **Deploy (`M9`):** Repo-ready Render/Fly + Vercel configs + one-command Docker Compose demo with seeded accounts.
  - **Domain unit (`ADR-0008`):** 1 `Clip` = 1 logged scan entry; counts toward `CredentialingThreshold` only when `redaction_status == "confirmed"` and `Review` passes the `ScanType` `Rubric`.
  - **Quarantine (`ADR-0004`):** Dual-prefix (`quarantine/raw/` + `clean/redacted/`), zero learner playback URLs until Reviewer/Director confirmation, Celery Beat purges confirmed raw media.
  - **Queue & Isolation (`ADR-0007`):** Least-loaded Cohort Reviewer auto-assignment + strict per-assignee object-level permissions.
  - **ADR home:** Root `DECISIONS.md` (`ADR-0001` … `ADR-0010`).
  - **Execution directive:** Continue recursively through AFK research resolution and OpenSpec milestones `M0` → `M11`, pausing only if a scope-changing HITL question or external blocker arises.

## Decisions so far

- Accepted human grilling Round 1 decisions recorded directly in `CONTEXT.md` and `DECISIONS.md` (`ADR-0001`–`ADR-0009`).

## Not yet specified

- Exact PDF engine ergonomics on macOS Apple Silicon host vs Linux Docker container for `M8` logbook export (WeasyPrint requires native `pango`/`gobject` dylibs on macOS host; verify Homebrew dylib availability vs lightweight pure-Python PDF fallback or WeasyPrint-in-Docker when reaching `M8`).

## Out of scope

- Real patient data (PHI), hospital PACS / HL7 / FHIR integration, native mobile apps, AI clinical diagnosis, and multi-clip `Study`/`Exam` containers (`ADR-0008`).
