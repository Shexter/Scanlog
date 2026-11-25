# ScanLog

> **Portfolio project. Synthetic and public data only. Not for clinical use.**

A point-of-care ultrasound (POCUS) training logbook, burned-in PHI pixel de-identification pipeline, and QA review platform built with **Django 5 + Django REST Framework + Celery + PostgreSQL + MinIO** and **Vue 3 (`<script setup>` + TypeScript + Pinia + Vite)**, paired with a comprehensive in-repo learning harness ([`learn/README.md`](./learn/README.md)).

## Quick Commands

```bash
make dev        # Start PostgreSQL, Redis, MinIO, Django, Celery worker + beat, and Vite
make test       # Run backend (pytest) and frontend (Vitest) test suites
make eval       # Run burned-in PHI OCR evaluation benchmark -> eval/results.md
make lint       # Run ruff (Python) and ESLint (Vue/TypeScript)
make typecheck  # Run mypy (Django/DRF) and vue-tsc
```

## Documentation Map

- [`learn/README.md`](./learn/README.md) — Recommended study order, request-flow architecture diagram, and FastAPI/React bridge cheat sheets.
- [`CONTEXT.md`](./CONTEXT.md) — Canonical domain glossary.
- [`DECISIONS.md`](./DECISIONS.md) — Architecture Decision Records (`ADR-0001` … `ADR-0010`).
- [`DATA_SOURCES.md`](./DATA_SOURCES.md) — Verified public ultrasound dataset sources and open licenses.
