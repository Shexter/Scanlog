# deploy-and-e2e Specification

## Purpose
Provide idempotent demo persona seeding, full-stack browser E2E verification across roles, cloud deployment blueprints, and complete portfolio documentation.

## Requirements

### Requirement: Idempotent demo environment seeding (`seed_demo`)
Running `python manage.py seed_demo` SHALL idempotently provision `demo_learner`, `demo_reviewer`, and `demo_director` accounts, a shared `Cohort`, four `ScanType`s with rubrics and illustrative thresholds, one confirmed+reviewed clip, and one quarantined clip ready for QA sign-off without duplicating records on repeated runs.

#### Scenario: Running `seed_demo` twice produces stable counts
- **WHEN** `call_command("seed_demo")` executes twice in succession
- **THEN** all three demo users, four `ScanType`s, and two demo clips MUST exist with identical counts across both runs

### Requirement: End-to-end Playwright browser journey across roles
The Playwright E2E suite SHALL sign in through the real Vue UI against the live Django API, confirm redaction and score a quarantined clip as `demo_reviewer`, verify updated progress as `demo_learner`, and verify the resulting `AuditEvent` rows as `demo_director`.

#### Scenario: Full quarantine-to-credentialing browser E2E passes
- **WHEN** `npx playwright test` executes against Django + Vite
- **THEN** Reviewer confirmation + rubric submission MUST transition the clip out of quarantine, increment `demo_learner`'s passed count, and appear in `demo_director`'s audit log
