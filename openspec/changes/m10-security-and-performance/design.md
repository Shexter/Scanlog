# Design: Milestone M10 — Security Hardening, Upload Validation, A11y & Caching

## Context

See `proposal.md` and `ponytail` standard-library/framework-first rules.

## Goals / Non-Goals

**Goals:**
- Built-in DRF `AnonRateThrottle` / `UserRateThrottle` subclasses (`accounts/throttles.py`) using Django's `CACHES` backend.
- Pure-Python magic-byte inspection (`scans/validators.py`) rewinding `uploaded_file.seek(0)` after reading the first 132 bytes so downstream `uploaded_file.read()` still receives the complete stream!
- Explicit cache invalidation (`cache.delete(SCAN_TYPES_CACHE_KEY)`) inside `upsert_scan_type_config()`.

**Non-Goals:**
- ClamAV antivirus daemon containers.

## Decisions

### 1. Rewinding File Stream After Magic-Byte Read
Reading `head = uploaded_file.read(132)` advances the file cursor; `validate_uploaded_clip_file` **must** call `uploaded_file.seek(0)` immediately afterwards so `create_clip_submission` writes all bytes intact to S3/MinIO!

### 2. TDD Commit Sequence
1. Commit `backend/tests/test_hardening.py` and `frontend/src/__tests__/a11y.spec.ts` (`test(m10): add failing rate limit, magic-byte validation, security header, cache, and a11y tests`).
2. Implement `accounts/throttles.py`, `scans/validators.py`, `config/middleware.py`, `ScanType` caching, and `AppLayout.vue` skip link; verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m10): implement throttling, magic-byte upload checks, security headers, caching, and skip link`).
3. Write `learn/10-security-and-performance.md` and commit (`docs(learn): add lesson 10 security hardening, caching, and accessibility`).

## Risks / Trade-offs

- **[Throttle state leakage across tests]** → Clear `cache.clear()` in rate-limit tests so throttle counters never bleed into other test cases.
