# Domain Docs

How engineering skills and OpenSpec workflows consume ScanLog's domain documentation.

## Before exploring or planning, read these

- **`CONTEXT.md`** at the repo root: the canonical single-context domain glossary. Pure domain concepts only — zero implementation details.
- **`DECISIONS.md`** at the repo root: numbered Architecture Decision Records (`ADR-0001` through `ADR-0010`). ScanLog consolidates ADRs into root `DECISIONS.md` (rather than splitting `docs/adr/*.md`) so learners and interviewers have a single narrative ledger.
- **`learn/README.md`** (once M0 lands): the architecture map and study order.

## Use the glossary's vocabulary

When naming models, serializers, API routes, Pinia stores, Vue components, OpenSpec specs, or tests, use the exact canonical terms from `CONTEXT.md` (e.g. `Clip`, `ScanType`, `Cohort`, `Rubric`, `Review`, `RedactionBox`, `AuditEvent`). Never drift to `_Avoid_` synonyms (`Study`, `Exam`, `Video`, `Student`, `Supervisor`).

## Flag ADR conflicts

If a change contradicts an ADR in `DECISIONS.md`, surface it explicitly before changing behavior:

> _Contradicts ADR-0004 (quarantine-until-confirmed), worth reopening because…_
