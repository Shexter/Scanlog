# security-and-performance Specification

## Purpose
Harden ScanLog's authentication and upload trust boundaries with rate limiting, binary magic-byte validation, HTTP security headers, keyboard skip-link accessibility, and read caching.

## Requirements

### Requirement: Login and clip upload rate limiting
The API SHALL rate-limit `POST /api/auth/login/` (`login` throttle scope) and `POST /api/clips/` (`upload` throttle scope), returning HTTP `429 Too Many Requests` when configured request budgets are exceeded.

#### Scenario: Exceeding login rate limit returns 429
- **WHEN** a client exceeds the configured `login` throttle rate on `POST /api/auth/login/`
- **THEN** DRF MUST reject subsequent login attempts within the window with HTTP `429 Too Many Requests`

### Requirement: Upload file size cap and magic-byte signature validation
`POST /api/clips/` MUST reject uploaded files exceeding `MAX_UPLOAD_BYTES` or lacking valid format magic bytes (`ftyp` at byte `4..8` for `mp4`; `DICM` at byte `128..132` for `dicom`) with HTTP `400 Bad Request` before storing objects or dispatching Celery tasks.

#### Scenario: Spoofed script renamed to `.mp4` or oversized upload is rejected
- **WHEN** a Learner uploads `#!/bin/sh\necho pwn` named `fake.mp4` (`media_format="mp4"`) or a file exceeding `MAX_UPLOAD_BYTES`
- **THEN** the API MUST respond HTTP `400 Bad Request` and persist zero `Clip` rows

### Requirement: HTTP security headers and keyboard skip-link accessibility
API responses MUST include `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `Permissions-Policy` headers, and `AppLayout` MUST provide a focusable `"Skip to main content"` link targeting `#main-content`.

#### Scenario: API response carries CSP and nosniff headers and UI exposes skip link
- **WHEN** a client requests `/api/health/` and mounts `AppLayout`
- **THEN** the HTTP response MUST carry `Content-Security-Policy` and `X-Content-Type-Options: nosniff`, and `AppLayout` MUST render `<a href="#main-content">Skip to main content</a>` targeting `<main id="main-content">`
