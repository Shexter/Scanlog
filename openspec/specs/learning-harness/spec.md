# learning-harness Specification

## Purpose
Provide interview readiness materials (`learn/interview.md`) and realistic hands-on debugging drill branches (`learn/break-it/`) grounded in ScanLog's actual codebase and measured benchmarks.

## Requirements

### Requirement: Technical interview guide and spoken scripts
`learn/interview.md` SHALL contain 15 technical Q&As referencing real ScanLog `file:line` locations, a 60-second spoken pitch, and a 3-minute architecture walkthrough script.

#### Scenario: Interview guide covers Django, Celery, DICOM/OCR, and Vue/Pinia
- **WHEN** a learner studies `learn/interview.md`
- **THEN** it MUST include 15 answered questions with `file:line` citations, a 60-second pitch, and a 3-minute walkthrough

### Requirement: Six `break-it/*` debugging branches with exposing tests
The repository SHALL provide 6 `break-it/*` git branches, each containing one realistic planted bug exposed by a failing automated test, documented with hidden `<details>` hints and fixes in `learn/break-it/README.md`.

#### Scenario: Checking out a `break-it/*` branch reproduces a targeted test failure while `main` stays green
- **WHEN** running the documented test command on any `break-it/01-*` … `break-it/06-*` branch
- **THEN** the exposing test MUST fail on that branch while `main` passes 100% of backend, frontend, and E2E suites
