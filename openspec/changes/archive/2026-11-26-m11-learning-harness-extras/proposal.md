# Proposal: Milestone M11 — Learning Harness Extras (`break-it/` Bug Branches & `interview.md`)

## Why

The Master Prompt specifies completing the ScanLog learning harness with:
1. **`learn/interview.md`**: 15 high-probability technical interview Q&As pointing to exact `file:line` implementations across Django/DRF/Celery/DICOM/OCR/Vue/Pinia, a 60-second spoken project pitch, and a 3-minute architecture walkthrough script.
2. **`learn/break-it/`**: 6 realistic bug-hunt git branches (`break-it/01-*` through `break-it/06-*`), each introducing one realistic bug paired with a failing test exposing it, plus `learn/break-it/README.md` cataloging symptoms, reproduction commands, and `<details>`-collapsed hints and root-cause fixes.
3. **`README.md` & `DECISIONS.md` polish**: Ensure all measured metrics (`100.0%` recall, `86.4%` precision, `581 ms` mean / `556 ms` median latency, `46.0x` speedup, `94%` backend coverage, `31` pytest + `9` Vitest + `1` Playwright E2E tests) are 100% consistent everywhere.

## What Changes

- Add `learn/interview.md`.
- Add `learn/break-it/README.md`.
- Sync `556 ms` median pipeline latency in `README.md` to match `eval/results.md`.
- After archiving M11 on `main` (so `main` remains 100% green and complete), branch 6 `break-it/*` git branches from `main`, verify each branch's planted bug fails its exposing test, and check out `main`.

## Capabilities

### New Capabilities
- `learning-harness`: Complete interview preparation guide (`learn/interview.md`) and interactive bug-fixing practice branches (`learn/break-it/README.md` + `break-it/*` git branches).

## Impact

- `learn/interview.md`, `learn/break-it/README.md`, `README.md`, and 6 local git branches `break-it/01-*` … `break-it/06-*`.
