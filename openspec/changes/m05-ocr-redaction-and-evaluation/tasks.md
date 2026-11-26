# Tasks: Milestone M5 — Static-Overlay OCR & Reproducible Evaluation Harness

## 1. TDD Red Phase (Failing OCR Detection & Benchmark Metric Tests)

- [x] 1.1 Write `backend/tests/test_ocr_and_eval.py` testing `detect_burned_in_text_boxes` on multi-position/multi-contrast burned-in PHI frames, speckle false-positive resistance, end-to-end MP4 upload auto-redaction, and benchmark precision/recall evaluation; confirm `pytest` fails and commit (`test(m5): add failing burned-in ocr detection and evaluation harness tests`)

## 2. TDD Green Phase (Tesseract Static-Overlay Engine & `eval/results.md`)

- [x] 2.1 Implement `backend/scans/ocr.py` and `eval/run_eval.py`, execute `make eval` to generate measured `eval/results.md` against downloaded public ultrasound samples, verify `make test`, `make lint`, and `make typecheck` exit `0`, and commit (`feat(m5): implement static-overlay tesseract ocr and reproducible eval benchmark`)

## 3. Learning Harness (Lesson 05)

- [ ] 3.1 Write `learn/05-ocr-redaction-and-evaluation.md` (temporal median static-overlay OCR, Tesseract preprocessing & box merging, precision/recall definitions for privacy redaction, verified `file:line` tour, exercises, and 5-question quiz) and commit (`docs(learn): add lesson 05 static-overlay ocr and redactor evaluation`)
