# ScanLog — POCUS Training Logbook, Burned-in PHI Redactor & QA Review Platform

[![CI](https://github.com/Shexter/Scanlog/actions/workflows/ci.yml/badge.svg)](https://github.com/Shexter/Scanlog/actions/workflows/ci.yml)
![Backend Coverage](https://img.shields.io/badge/backend%20coverage-94%25-10b981)
![Stack](https://img.shields.io/badge/stack-Django%205%20%7C%20DRF%20%7C%20Celery%20%7C%20Vue%203%20%7C%20TypeScript-2dd4bf)

> **Portfolio project. Synthetic and public data only. Not for clinical use.**

📄 **[View the 12-Slide Presentation PDF (`docs/ScanLog-Presentation.pdf`)](./docs/ScanLog-Presentation.pdf)** · 📊 **[Editable PowerPoint Deck (`docs/ScanLog-Presentation.pptx`)](./docs/ScanLog-Presentation.pptx)** · 🎙️ **[Non-Technical Presenter Script (`docs/PRESENTATION_SCRIPT.md`)](./docs/PRESENTATION_SCRIPT.md)**

![ScanLog Walkthrough](./docs/assets/scanlog-demo.gif)

---

## The Problem

1. **Spreadsheet Credentialing Drift:** Clinicians learning point-of-care ultrasound (POCUS) must log reviewed scans across application types (`FAST`, `Lung`, `Cardiac`, `Ocular`) before credentialing. Many residency and fellowship programs still track scans in disconnected spreadsheets.
2. **Pixel-Burned PHI Leaks:** Ultrasound cine loops routinely burn patient names, MRNs, and dates of birth **directly into image pixels**. Stripping DICOM header tags alone leaves pixel PHI intact—leaking protected health information when clips are shared for teaching or QA.

**ScanLog** solves both in a single role-isolated platform: every uploaded MP4 or DICOM enters a **5-stage Celery de-identification pipeline** (`extract_frames` → `scrub_dicom_tags` → `detect_burned_in_text` → `apply_redaction` → `await_human_confirmation`) and stays **quarantined** (zero learner playback URLs issued) until an assigned Reviewer verifies the `<canvas>` redaction boxes and signs off.

---

## Measured Redactor Benchmark (`make eval`)

Reproducible with one command against verified open-licensed ultrasound imagery ([`DATA_SOURCES.md`](./DATA_SOURCES.md)) + deterministic `Faker` burned-in PHI overlays ([`eval/results.md`](./eval/results.md)).

> **Read this number narrowly.** The headline suite uses synthetic, **static, horizontal** text that this repo draws itself. That is exactly the case the detector is built for, since it OCRs a temporal median of 5 keyframes. The stress suites below break that assumption, and recall drops sharply. Quarantine plus human sign-off (`ADR-0004`) is the safety net, not the OCR.

| Metric (headline suite: static horizontal overlays) | Measured Result |
|---|---|
| **PHI Region Recall** | **98.9%** (`89 / 90` burned-in PHI lines across high, medium, and dim-gain contrast tiers) |
| **Redaction Box Precision** | **88.1%** (`89 / 101` boxes · `93.2%` F1 — recall-biased prior to human Reviewer confirmation) |
| **Mean Pipeline Latency / Clip** | **~0.5 s (`476 ms` mean / `456 ms` median)** per 45-frame H.264 clip (`572 ms` p95) |
| **Static-Overlay Keyframe Sampling** | **OCR on `5` sampled keyframes instead of all `45` frames** (`~358 ms` OCR stage) |

**Stress suites** (10 clips each, scored on stress lines only):

| Suite | Recall | Why |
|---|---|---|
| Ticking clock + frame counter | `100%` (`20/20`) | Digits change but the position doesn't, so the median still holds text there |
| Caliper label on 6 of 45 frames | `20%` (`2/10`) | The temporal median erases short-lived text |
| Text rotated 90° | `0%` (`0/10`) | Tesseract runs in horizontal mode only |
| 9 px font | `95%` (`19/20`) | Below the tuned 14–19 px range, but mostly still readable |
| Text over the B-mode sector | `55%` (`11/20`) | Speckle background breaks the dark-margin preprocessing |

**Known limits:** transient overlays, rotated or curved text, faint text on anatomy, and real vendor fonts aren't covered. After burning, `apply_redaction` re-runs OCR on the output and sets `residual_text_detected` for the reviewer. That check is the same OCR on the same keyframes, so it shares these blind spots (it flagged 3 of 28 stress misses). Treat it as a hint, not a guarantee.

---

## Architecture

```mermaid
flowchart LR
    subgraph SPA["Vue 3 + TypeScript + Pinia SPA"]
        UI["Role Workspaces + Custom <canvas> ClipViewer"]
        API_CLIENT["OpenAPI-Typed Fetch Client (CSRF + Session Cookie)"]
        UI --> API_CLIENT
    end

    subgraph Backend["Django 5 + DRF + Celery"]
        DRF["DRF ViewSets + Object-Level Permissions"]
        SVC["Explicit Services (Queue Routing, Rubrics, PDF, Audit)"]
        CHAIN["Celery 5-Stage Chain:\nExtract -> PS3.15 Scrub -> Static-Overlay OCR -> FFmpeg Burn -> Quarantine"]
        BEAT["Celery Beat:\nPurge Confirmed Raw Media"]
        DRF --> SVC --> CHAIN
    end

    PG[("PostgreSQL 16")]
    REDIS[("Redis 7")]
    S3[("MinIO / S3\nPresigned Expiring URLs")]

    API_CLIENT -- "/api (SameSite=Lax + X-CSRFToken)" --> DRF
    SVC <--> PG
    SVC <--> S3
    CHAIN <--> REDIS
    CHAIN <--> S3
    BEAT --> S3
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **API & Auth** | Django 5.2, Django REST Framework, `drf-spectacular` (`/api/docs/`), `SessionAuthentication` + `HttpOnly` cookie + CSRF, Django Groups + custom object-level permissions |
| **Async & Media** | Celery + Redis + Celery Beat, `pydicom` (NEMA PS3.15 Basic Confidentiality Profile), Tesseract 5 (`pytesseract`), `ffmpeg`, `ReportLab` PDF export |
| **Database & Storage** | PostgreSQL 16, S3-compatible private bucket (`MinIO` locally, `boto3` S3v4 presigned URLs) |
| **Frontend** | Vue 3 (`<script setup>` + TypeScript), Vite 6, Pinia, Vue Router, `openapi-typescript` generated client, custom HTML5 `<video>` + `<canvas>` redaction editor |
| **Testing & Quality** | `pytest-django`, `factory_boy`, `Vitest` + `@vue/test-utils`, `Playwright` Chromium E2E, `ruff`, `mypy` (`django-stubs`), `ESLint`, `vue-tsc`, GitHub Actions CI |
| **Deploy** | Docker Compose, Render (`render.yaml`), Fly.io (`fly.toml`), Vercel (`frontend/vercel.json`) |

---

## One-Command Local Run

```bash
make dev
```

Starts PostgreSQL, Redis, MinIO (auto-provisioned private bucket), Django (`http://localhost:8000`, Swagger UI at `http://localhost:8000/api/docs/`), Celery worker + beat, seeded demo data, and Vite (`http://localhost:5173`).

### Seeded Demo Accounts (Password: `scanlog-demo-2026!`)

| Role | Username | Capabilities |
|---|---|---|
| **Learner** | `demo_learner` | Upload MP4/DICOM clips, track illustrative credentialing progress bars, export PDF logbook |
| **Reviewer** | `demo_reviewer` | Inspect quarantined clips, draw/move/delete `<canvas>` redaction boxes, confirm redactions, score rubrics, pin timestamped feedback |
| **Program Director** | `demo_director` | Configure scan-type thresholds & rubrics, reassign reviewers, manage cohorts, search immutable audit log |

### Developer & Verification Commands

```bash
make test        # Run backend pytest + frontend Vitest suites
make test-e2e    # Run full-stack Playwright Chromium E2E journey
make eval        # Regenerate eval/results.md burned-in PHI redaction benchmark
make lint        # Run ruff + ESLint
make typecheck   # Run mypy + vue-tsc
make schema      # Export OpenAPI JSON from Django and regenerate frontend TypeScript types
```

---

## Learning Harness (`learn/`)

Built alongside the codebase to bridge **React + FastAPI** mental models into **Vue 3 + Django 5**:

- [`learn/README.md`](./learn/README.md) — Study order, end-to-end request diagram, and Django↔FastAPI / Vue↔React cheat sheets.
- `learn/00-*.md` through `learn/10-*.md` — Milestone lessons with `file:line` tours, traced requests, exercises, and quizzes.
- [`learn/break-it/README.md`](./learn/break-it/README.md) — Debugging drill branches with planted realistic bugs and exposing tests.
- [`DECISIONS.md`](./DECISIONS.md) & [`CONTEXT.md`](./CONTEXT.md) — 10 Architecture Decision Records and canonical domain glossary.
- [`learn/interview.md`](./learn/interview.md) — 15 technical interview Q&As, 60-second pitch, and 3-minute architecture walkthrough.
