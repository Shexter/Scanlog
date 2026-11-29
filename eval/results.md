# ScanLog Burned-in PHI Redactor Evaluation (`eval/results.md`)

> **Portfolio project. Synthetic and public data only. Not for clinical use.**

## Reproduction Command

```bash
make eval
# Equivalent to: uv run --project backend python eval/run_eval.py
```

## Benchmark Design

- **Clips evaluated:** `30` multi-frame H.264 ultrasound cine loops (`45` frames/clip = `1350` total frames at `640x480`).
- **Deterministic seed:** `20261125` (`Faker` + `numpy.random.default_rng`).
- **Underlying ultrasound imagery:** Real public B-mode ultrasound anatomy from `pydicom-data` (`MIT`) and `jannisborn/covid19_ultrasound` (`CC-BY-4.0` allowlisted subset; see [`DATA_SOURCES.md`](../DATA_SOURCES.md)).
- **Synthetic PHI ground truth:** `90` burned-in PHI text lines (`3` per clip: Patient Name, MRN + DOB, and Probe/Site Header) across 3 contrast tiers (`high: 225–250`, `medium: 175–215`, `low: 145–174`), 3 font sizes (`14px`, `16px`, `19px`), and 4 screen corners/margins.
- **Metric definitions:**
  - **PHI Region Recall:** Fraction of ground-truth PHI lines with `>= 80%` pixel area covered by predicted `RedactionBox` regions.
  - **Box Precision:** Fraction of predicted `RedactionBox` regions intersecting genuine ground-truth text (vs false positives on B-mode speckle).

## Overall Summary Metrics

| Metric | Value |
|---|---|
| **PHI Region Recall** | **98.9%** (`89 / 90` PHI lines covered) |
| **Redaction Box Precision** | **88.1%** (`89 / 101` predicted boxes on true text) |
| **F1 Score** | **93.2%** |
| **Mean End-to-End Pipeline Time / Clip** | **1636 ms** (extract + temporal-median OCR + FFmpeg H.264 re-encode) |
| **Median (p50) Pipeline Time / Clip** | **1587 ms** |
| **p95 Pipeline Time / Clip** | **1924 ms** |
| **Mean Static-Overlay OCR Stage Time** | **974 ms / clip** (runs OCR on `5` sampled keyframes instead of all `45` frames) |

## Breakdown by Contrast Tier

| Contrast Tier | Luminance Range (0–255) | Recall | Precision |
|---|---|---|---|
| **High** | `225–250 (Crisp White)` | `100.0%` (`30/30`) | `81.1%` (`30/37`) |
| **Medium** | `175–215 (Standard Gray)` | `96.7%` (`29/30`) | `96.8%` (`30/31`) |
| **Low** | `145–174 (Faint / Dim Gain)` | `100.0%` (`30/30`) | `87.9%` (`29/33`) |

## Post-Redaction Verifier (headline suite)

`apply_redaction` re-runs OCR on the burned output and sets `Clip.residual_text_detected` when it can still read text.

| Check | Result |
|---|---|
| Missed PHI lines whose clip was flagged | `0 / 1` |
| Fully-redacted clips flagged anyway (false alarm) | `4 / 29` |

## Stress Suites (not in the headline number)

`10` clips per suite, same seed, imagery and pipeline. Only the stress lines are scored. GT for a line that changes or moves is the union of its boxes across all frames.

| Suite | What it stresses | Recall | Missed lines flagged by verifier |
|---|---|---|---|
| `ticking_clock` | Clock (HH:MM:SS) + frame counter that change every frame, fixed position | `100.0%` (`20/20`) | `0/0` |
| `transient_label` | Caliper label visible on only 6 consecutive frames out of 45 | `20.0%` (`2/10`) | `0/8` |
| `rotated_90` | Patient name drawn vertically along the left edge | `0.0%` (`0/10`) | `0/10` |
| `tiny_font` | 9 px font (below the 14-19 px headline range) | `95.0%` (`19/20`) | `1/1` |
| `over_anatomy` | Text drawn on the B-mode sector instead of the dark margin | `55.0%` (`11/20`) | `2/9` |

## What This Benchmark Does Not Show

- **It is partly circular.** The PHI is synthetic, horizontal, static text that this repo draws itself, and the detector samples 5 keyframes because it assumes overlays are static. The headline recall holds for that setup only.
- **No real scanner overlays.** Vendor fonts, anti-aliasing, compression artifacts and UI chrome from real devices are not represented.
- **Known detector limits** (see stress suites): text that appears on few frames can fall between sampled keyframes; Tesseract runs in horizontal mode only, so rotated or curved text is weak; very small fonts and text drawn over speckle are below the tuned range.
- **The verifier is not independent.** It is the same OCR on the same 5 keyframes, so it shares the detector's blind spots (transient, rotated, on-anatomy text) and mostly catches near-misses. It also false-alarms on speckle. Treat the flag as a hint for the reviewer, not as proof of a clean clip.

## Why Quarantine-Until-Confirmed Still Matters (`ADR-0004`)

Even high automated recall is never treated as clinical-grade perfection without human verification. Every uploaded clip in ScanLog remains **quarantined** (zero learner playback URLs issued) until an assigned Reviewer or Program Director visually inspects the candidate redaction boxes in the canvas editor and explicitly confirms sign-off.
