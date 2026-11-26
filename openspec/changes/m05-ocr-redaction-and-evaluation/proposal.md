# Proposal: Milestone M5 — Static-Overlay Burned-in Text OCR & Reproducible Evaluation Harness

## Why

Ultrasound cine loops carry patient names, MRNs, and dates of birth burned directly into image pixels (`ADR-0004`, `ADR-0005`). ScanLog needs a vendor-agnostic, fast OCR detector (`scans/ocr.py`) that finds burned-in text across varied positions, font sizes, and contrasts without running OCR on all 90+ cine frames—plus a deterministic one-command benchmark (`make eval` → `eval/results.md`) measuring real precision, recall, and per-clip processing latency on public ultrasound imagery.

## What Changes

- Implement static-overlay burned-in text detection in `backend/scans/ocr.py`:
  - Temporal median projection across sampled keyframes (`np.median(frames, axis=0)`) + keyframe-0 pass to suppress moving B-mode speckle while catching both stationary banners and dynamic clock overlays (`ADR-0005`).
  - Dual-polarity / contrast-enhanced `2x` bicubic preprocessing fed to Tesseract (`--oem 3 --psm 11`), filtering low-confidence noise, padding character edges, and merging horizontally adjacent word boxes + overlapping multi-pass detections into clean normalized `[0.0, 1.0]` `RedactionBox` regions.
- Implement `eval/run_eval.py` (`make eval`):
  - Fetches verified public ultrasound samples via `scripts/download_data.py` (`pydicom-data` MIT + `covid19_ultrasound` `CC-BY-4.0`).
  - Synthesizes deterministic Faker patient overlays (names, DOBs, MRNs, institution headers) across 30 multi-frame clips spanning varied font sizes, positions (top-left, top-right, bottom bar, side margin), and contrast tiers (high, medium, low).
  - Measures ground-truth PHI region coverage **recall**, predicted box **precision**, **F1**, end-to-end redaction pipeline wall-clock latency per clip (mean, p50, p95), and static-overlay speedup vs per-frame OCR, writing `eval/results.md`.
- Write `backend/tests/test_ocr_and_eval.py` testing real Tesseract detection on burned-in synthetic PHI frames, end-to-end upload auto-redaction of burned-in text, and evaluation metric calculation.
- Author `learn/05-ocr-redaction-and-evaluation.md`.

## Non-goals

- Interactive frontend `<canvas>` box drawing/editing (`M7`).

## Capabilities

### New Capabilities
- `ocr-and-evaluation`: Static-overlay Tesseract burned-in text detection, box clustering/padding, and deterministic Faker + public-ultrasound precision/recall/latency benchmark (`eval/results.md`).

### Modified Capabilities

## Impact

- `backend/scans/ocr.py`
- `eval/run_eval.py`, `eval/results.md`
- `backend/tests/test_ocr_and_eval.py`
- `learn/05-ocr-redaction-and-evaluation.md`
