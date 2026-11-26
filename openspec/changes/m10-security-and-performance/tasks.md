# Tasks: Milestone M10 — Security Hardening, Upload Validation, A11y & Caching

## 1. TDD Red Phase (Failing Hardening & A11y Tests)

- [x] 1.1 Write `backend/tests/test_hardening.py` (testing `429` login throttling, spoofed `.mp4`/`.dcm` magic-byte rejection, `MAX_UPLOAD_BYTES` rejection, `Content-Security-Policy` / `nosniff` / `DENY` headers, and `ScanType` cache invalidation) and `frontend/src/__tests__/a11y.spec.ts` (testing keyboard skip-to-main-content link & landmarks); confirm both fail and commit (`test(m10): add failing rate limit, magic-byte validation, security header, cache, and a11y tests`)

## 2. TDD Green Phase (Throttles, Magic-Byte Validator, Headers, Caching & Skip Link)

- [x] 2.1 Implement `backend/accounts/throttles.py`, `backend/scans/validators.py`, `backend/config/middleware.py`, `ScanType` caching in `credentialing/{services,views}.py`, production security settings in `config/settings.py`, and skip link in `frontend/src/components/AppLayout.vue`, verifying `make test`, `make lint`, and `make typecheck` exit `0`, then commit (`feat(m10): implement throttling, magic-byte upload checks, security headers, caching, and skip link`)

## 3. Learning Harness (Lesson 10)

- [ ] 3.1 Write `learn/10-security-and-performance.md` (DRF throttling, magic-byte file verification & stream cursor rewind, CSP/HSTS/SameSite defense-in-depth, cache invalidation, keyboard a11y, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 10 security hardening, caching, and accessibility`)
