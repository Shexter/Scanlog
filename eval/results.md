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
| **PHI Region Recall** | **100.0%** (`90 / 90` PHI lines covered) |
| **Redaction Box Precision** | **86.4%** (`89 / 103` predicted boxes on true text) |
| **F1 Score** | **92.7%** |
| **Mean End-to-End Pipeline Time / Clip** | **581 ms** (extract + temporal-median OCR + FFmpeg H.264 re-encode) |
| **Median (p50) Pipeline Time / Clip** | **556 ms** |
| **p95 Pipeline Time / Clip** | **744 ms** |
| **Mean Static-Overlay OCR Stage Time** | **443 ms / clip** vs ~`20376 ms` naive per-frame OCR (**`46.0x` speedup**) |

## Breakdown by Contrast Tier

| Contrast Tier | Luminance Range (0–255) | Recall | Precision |
|---|---|---|---|
| **High** | `225–250 (Crisp White)` | `100.0%` (`30/30`) | `81.1%` (`30/37`) |
| **Medium** | `175–215 (Standard Gray)` | `100.0%` (`30/30`) | `93.5%` (`29/31`) |
| **Low** | `145–174 (Faint / Dim Gain)` | `100.0%` (`30/30`) | `85.7%` (`30/35`) |

## Why Quarantine-Until-Confirmed Still Matters (`ADR-0004`)

Even high automated recall is never treated as clinical-grade perfection without human verification. Every uploaded clip in ScanLog remains **quarantined** (zero learner playback URLs issued) until an assigned Reviewer or Program Director visually inspects the candidate redaction boxes in the canvas editor and explicitly confirms sign-off.
