# Proposal: Milestone M10 — Security Hardening, Upload Magic-Byte Validation, A11y & Caching

## Why

Before declaring ScanLog production-grade, trust boundaries (`POST /api/auth/login/` and `POST /api/clips/`) need rate limiting against brute-force and storage exhaustion, binary magic-byte verification rejecting spoofed files before `ffmpeg`/`pydicom` touch them, strict HTTP security headers (`Content-Security-Policy`, `Referrer-Policy`, `Permissions-Policy`, `X-Content-Type-Options`), keyboard skip-link accessibility, and cached `ScanType` catalog reads.

## What Changes

- Add DRF throttle classes (`LoginRateThrottle`, `UploadRateThrottle`) in `backend/accounts/throttles.py` wired to `/api/auth/login/` and `ClipViewSet.create`.
- Add `backend/scans/validators.py` enforcing `MAX_UPLOAD_BYTES` and binary magic-byte headers (`ftyp` at offset `4..8` for MP4; `DICM` at offset `128..132` for DICOM) inside `ClipSerializer.validate`.
- Add `backend/config/middleware.py` (`SecurityHeadersMiddleware`) + production TLS/HSTS settings in `backend/config/settings.py`.
- Add cache-aside + explicit invalidation on `ScanTypeViewSet.list` / `upsert_scan_type_config` (`django.core.cache`).
- Add accessible `<a href="#main-content" class="skip-link">` keyboard bypass and landmark attributes in `frontend/src/components/AppLayout.vue`.
- Write `backend/tests/test_hardening.py` and `frontend/src/__tests__/a11y.spec.ts`.
- Author `learn/10-security-and-performance.md`.

## Non-goals

- External WAF or CDN provider provisioning.

## Capabilities

### New Capabilities
- `security-and-performance`: Endpoint rate throttling, upload size & magic-byte validation, HTTP security headers, `ScanType` cache invalidation, and keyboard skip-link accessibility.

### Modified Capabilities

## Impact

- `backend/accounts/{throttles,views}.py`
- `backend/scans/{validators,serializers,views}.py`
- `backend/credentialing/{services,views}.py`
- `backend/config/{middleware,settings}.py`
- `frontend/src/components/AppLayout.vue`
- `backend/tests/test_hardening.py`, `frontend/src/__tests__/a11y.spec.ts`
- `learn/10-security-and-performance.md`
