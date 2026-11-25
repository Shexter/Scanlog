# platform-foundation Specification

## Purpose
Establish ScanLog's foundational monorepo layout, local and containerized development commands, readiness health check, continuous integration quality gates, and entry-level learning harness guide.

## Requirements

### Requirement: Backend readiness health endpoint
The system SHALL expose an unauthenticated readiness endpoint at `GET /api/health/` returning HTTP `200 OK` with JSON payload `{"status": "ok", "service": "scanlog-api"}`.

#### Scenario: Health check succeeds when API is reachable
- **WHEN** a client sends `GET /api/health/`
- **THEN** the API MUST respond with HTTP `200` and JSON body `{"status": "ok", "service": "scanlog-api"}`

### Requirement: Unified Makefile developer entrypoints
The repository MUST provide root `Makefile` targets `make dev`, `make test`, `make eval`, `make lint`, and `make typecheck` that execute deterministically across local development and CI.

#### Scenario: Running automated test suite from root
- **WHEN** a developer runs `make test`
- **THEN** both backend tests (`pytest`) and frontend component tests (`vitest run`) MUST execute and exit `0` only if all assertions pass

#### Scenario: Running evaluation harness CLI skeleton
- **WHEN** a developer runs `make eval`
- **THEN** the evaluation entrypoint MUST execute without error and confirm evaluation harness readiness

### Requirement: Containerized stack orchestration
The repository SHALL include a `docker-compose.yml` orchestrating PostgreSQL, Redis, MinIO (with automatic private bucket provisioning), Django API, Celery worker, Celery beat, and Vite frontend proxy.

#### Scenario: Validating Docker Compose configuration
- **WHEN** `docker compose config` is evaluated against `.env.example` defaults
- **THEN** all seven service definitions MUST validate cleanly without missing variables or syntax errors

### Requirement: Non-clinical portfolio disclaimer and learning map
The repository MUST display the non-clinical synthetic/public-data disclaimer in `README.md` and provide `learn/README.md` plus `learn/00-setup-and-project-layout.md` containing the study roadmap, end-to-end Mermaid architecture diagram, and FastAPI/React equivalence tables.

#### Scenario: Learner opens the study map
- **WHEN** a developer reads `learn/README.md` and `learn/00-setup-and-project-layout.md`
- **THEN** they MUST find the ordered milestone syllabus, a Mermaid diagram of an end-to-end synchronous + async request, Django↔FastAPI and Vue↔React mapping tables, `file:line` code tour references, hands-on exercises, and a 5-question hidden-answer quiz
