# auth-and-permissions Specification

## Purpose
Guarantee authenticated session + CSRF access control, role-group enforcement, automatic least-loaded cohort reviewer assignment, and strict object-level clip isolation across Learners, Reviewers, and Program Directors.

## Requirements

### Requirement: Session authentication and CSRF handshake
The API SHALL authenticate browser clients via `HttpOnly` session cookies paired with CSRF verification on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`), providing `GET /api/auth/csrf/`, `POST /api/auth/login/`, `POST /api/auth/logout/`, and `GET /api/auth/me/`.

#### Scenario: Login succeeds and records audit event
- **WHEN** a user posts valid credentials with a valid CSRF token to `POST /api/auth/login/`
- **THEN** the API MUST respond `200 OK` with user identity + role, set an `HttpOnly` `sessionid` cookie, and append a `user.authenticated` `AuditEvent`

#### Scenario: State-changing request without CSRF token is rejected
- **WHEN** an authenticated session client with CSRF checks enforced sends `POST /api/auth/logout/` without an `X-CSRFToken` header
- **THEN** Django/DRF MUST reject the request with HTTP `403 Forbidden`

### Requirement: Object-level clip isolation against IDOR
A Learner MUST only be able to retrieve or list their own `Clip` records, a Reviewer MUST only be able to retrieve or list `Clip` records explicitly assigned to them (`assigned_reviewer == user`), and a Program Director SHALL have cohort-wide read and management access.

#### Scenario: Learner cannot fetch another Learner's clip by UUID
- **WHEN** Learner A requests `GET /api/clips/<learner_b_clip_uuid>/`
- **THEN** the API MUST deny access (`404 Not Found` or `403 Forbidden`) and leak zero metadata from Learner B's clip

#### Scenario: Reviewer cannot fetch another Reviewer's assigned clip by UUID
- **WHEN** Reviewer A requests `GET /api/clips/<reviewer_b_clip_uuid>/`
- **THEN** the API MUST deny access (`404 Not Found` or `403 Forbidden`)

#### Scenario: Program Director can fetch clips across cohorts
- **WHEN** a Program Director requests `GET /api/clips/<any_clip_uuid>/`
- **THEN** the API MUST return HTTP `200 OK` with the clip representation

### Requirement: Least-loaded Cohort Reviewer auto-assignment
When a Learner belonging to a `Cohort` creates/uploads a `Clip`, the system SHALL automatically assign the active Reviewer in that `Cohort` who currently has the fewest open (unreviewed or quarantined) assigned clips.

#### Scenario: Clip routes to Reviewer with smaller open queue
- **WHEN** Cohort 1 has Reviewer A (2 open assigned clips) and Reviewer B (0 open assigned clips) and Learner L in Cohort 1 submits a new Clip
- **THEN** `assign_least_loaded_reviewer` MUST set `clip.assigned_reviewer = Reviewer B`
