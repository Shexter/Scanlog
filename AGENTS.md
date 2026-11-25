# ScanLog — Agent Instructions

Portfolio POCUS (point-of-care ultrasound) logbook, burned-in PHI redaction pipeline, and QA review platform built with **Django 5 + DRF + Celery + PostgreSQL + MinIO** and **Vue 3 (`<script setup>` + TypeScript + Pinia + Vite)**, paired with an in-repo **learning harness (`learn/`)** for a React/FastAPI engineer.

> **Mandatory disclaimer:** Portfolio project. Synthetic and public data only. Not for clinical use.

## Startup & Workflow Discipline

1. At the start of every session, read `DECISIONS.md`, `CONTEXT.md`, `.scratch/scanlog/map.md`, and `learn/README.md` (once M0 lands).
2. Cross-cutting ambiguous architecture or domain questions belong on the Wayfinder map (`.scratch/scanlog/map.md`). Milestone specifications and task checklists (`m00` through `m11`) live in `openspec/`.
3. **Strict TDD commit history:** For every feature milestone, commit the **failing test (`test: ...`) BEFORE** committing the implementation (`feat: ...`) that turns it green, so `git log` teaches red → green step by step.
4. **Learning harness parity:** Every milestone `MN` ends with green tests/lint/typecheck AND its corresponding `learn/NN-*.md` lesson committed before archiving the OpenSpec change.
5. **Ponytail (lazy senior dev) discipline:** Idiomatic Django & Vue, stdlib/framework built-ins first, thin views + explicit service functions, zero speculative abstractions, sparse `# LEARN:` comments only where Django/Vue differs non-obviously from FastAPI/React.
6. **Object-level security & query hygiene:** Every resource check enforces object-level isolation (`Learner` → own clips; `Reviewer` → assigned queue only; `Director` → cohort-wide). List endpoints use `select_related` / `prefetch_related` and assert query counts via `django_assert_num_queries`.

## Agent skills

### Issue tracker

Issues and Wayfinder decision maps live as local Markdown files under `.scratch/scanlog/`. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context layout: canonical glossary in root `CONTEXT.md` and numbered ADRs in root `DECISIONS.md`. See `docs/agents/domain.md`.
