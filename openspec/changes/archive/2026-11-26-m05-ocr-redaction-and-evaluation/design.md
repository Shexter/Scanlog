# Design: Milestone M5 — Static-Overlay OCR & Reproducible Evaluation Harness

## Context

See `proposal.md`, `ADR-0005` in `DECISIONS.md`, and `DATA_SOURCES.md`.

## Goals / Non-Goals

**Goals:**
- High recall across bright-on-dark (`240` on `15`), medium-contrast (`185` on `35`), and lower-contrast (`135` on `45`) burned-in overlays in top-left, top-right, and bottom-bar positions.
- High precision by filtering tiny non-alphanumeric ultrasound speckle noise (`conf < 35`, `< 2` alphanumeric characters unless adjacent to a word line, aspect/size sanity checks).
- Real download + execution on verified `pydicom-data` (`MIT`) and `covid19_ultrasound` (`CC-BY-4.0`) frames via `make eval` producing `eval/results.md`.

**Non-Goals:**
- GPU deep-learning OCR weights (e.g. multi-hundred-MB EasyOCR PyTorch models) — Tesseract 5 LSTM (`--oem 3 --psm 11`) runs natively in <250ms on CPU in CI and Docker without 1.5 GB container bloat (`ponytail`).

## Decisions

### 1. Temporal Median + Dual Contrast Preprocessing (`scans/ocr.py`)
1. Given `frames` (`k <= 5` sampled keyframes from `extract_sampled_frames`):
   - Compute `median_frame = np.median(np.stack(frames, axis=0), axis=0).astype(np.uint8)` (averages out moving B-mode speckle while preserving stationary pixel banners razor-sharp!).
   - Also inspect `frames[0]` if `len(frames) > 1` and `np.abs(frames[0].astype(int) - median_frame.astype(int)).max() > 25` in border regions, catching ticking timestamps.
2. Convert frame to luminance, upscale `2x` bicubic, invert (`255 - gray`) with percentile contrast stretch so light-on-dark ultrasound text becomes crisp dark-on-white glyphs for Tesseract `--oem 3 --psm 11`.
3. Group word boxes sharing vertical overlap on the same text line and horizontal gap `< 3.5 * line_height`, pad by `6px` horizontally / `4px` vertically (so descenders like `g`, `y`, `p` and leading capitals are completely blacked out!), and merge overlapping boxes across passes.

### 2. Evaluation Metric Definitions (`eval/run_eval.py`)
- **Ground-Truth Token Recall (Privacy Metric):** A synthetic burned-in PHI line/box $G_i$ is counted as **recalled (TP)** if the union of predicted `RedactionBox`es covers $\ge 80\%$ of $G_i$'s tight character bounding area (`intersection_area(G_i, union(P)) / area(G_i) >= 0.80`).
- **Predicted Box Precision (Usability Metric):** A predicted `RedactionBox` $P_j$ is counted as **precise (TP)** if it overlaps at least one ground-truth overlay on the frame (`intersection_area(P_j, union(G)) > 0`), rather than firing falsely on clean ultrasound anatomy/speckle. (Pre-existing burned-in scale ticks on raw public frames are masked out along margins before rendering controlled Faker ground-truth overlays so ground truth is 100% exact!)

### 3. TDD Commit Sequence
1. Commit `backend/tests/test_ocr_and_eval.py` testing `detect_burned_in_text_boxes` on multi-frame synthetic burned-in PHI (asserting recall == 1.0 on planted header/footer PHI and zero boxes on blank speckle), end-to-end upload auto-redacting burned-in text without manual boxes, and `eval/run_eval.py` metric computation (`test(m5): add failing burned-in ocr detection and evaluation harness tests`).
2. Implement `backend/scans/ocr.py` and `eval/run_eval.py`, run `make eval` to generate real `eval/results.md`, verify `make test`, `make lint`, and `make typecheck` pass, and commit (`feat(m5): implement static-overlay tesseract ocr and reproducible eval benchmark`).
3. Write `learn/05-ocr-redaction-and-evaluation.md` and commit (`docs(learn): add lesson 05 static-overlay ocr and redactor evaluation`).

## Risks / Trade-offs

- **[Pre-existing scale bars on public frames]** → Public POCUS MP4/JPG frames sometimes contain non-PHI depth-scale numbers (`5cm`, `10cm`, `TIS 0.4`) along the right edge. When constructing controlled ground-truth benchmark clips from public ultrasound frames in `eval/run_eval.py`, cropping the clean central B-mode fan into a clean ultrasound frame canvas before stamping randomized Faker PHI overlays guarantees ground-truth labels are 100% exact (no unannotated pre-existing machine text counted as false positives!).
