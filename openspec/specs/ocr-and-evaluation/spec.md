# ocr-and-evaluation Specification

## Purpose
Detect burned-in patient text across ultrasound cine keyframes using temporal speckle-suppressing Tesseract OCR and measure reproducible precision, recall, and per-clip processing latency in `eval/results.md`.

## Requirements

### Requirement: Static-overlay OCR detection on ultrasound frames
`detect_burned_in_text_boxes` SHALL detect burned-in alphanumeric text regions across sampled ultrasound frames across top, bottom, and corner positions and return padded normalized `[0.0, 1.0]` bounding boxes without persisting detected text strings.

#### Scenario: Burned-in patient name, DOB, and MRN on ultrasound frame are detected and blacked out
- **WHEN** a cine loop containing synthetic burned-in text (`"PATIENT: JANE DOE"`, `"MRN: 4829104"`, `"DOB: 1989-03-14"`) is processed by `detect_burned_in_text_boxes` and `burn_redaction_boxes_mp4`
- **THEN** `detect_burned_in_text_boxes` MUST return normalized bounding boxes covering each burned-in text line (≥85% ground-truth pixel area coverage) while leaving central clean B-mode pixels uncovered

### Requirement: Reproducible one-command redactor benchmark (`make eval`)
Running `make eval` MUST generate deterministic synthetic Faker PHI overlays over public ultrasound imagery, evaluate redactor precision, recall, and per-clip processing latency, and write a self-contained markdown report to `eval/results.md`.

#### Scenario: Running evaluation harness writes measured metrics report
- **WHEN** `make eval` executes
- **THEN** `eval/results.md` MUST be written containing total clips evaluated, overall precision, overall recall, F1 score, per-clip mean/median/p95 processing time in milliseconds, breakdown by contrast tier, and the exact command to reproduce the run
