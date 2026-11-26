"""Reproducible burned-in PHI redaction benchmark (`make eval` -> `eval/results.md`).

Downloads verified public ultrasound frames/clips (`DATA_SOURCES.md`), stamps
synthetic Faker patient identifiers across varied positions, font sizes, and
contrast tiers, runs ScanLog's static-overlay OCR + FFmpeg redaction pipeline,
and writes measured precision, recall, F1, and per-clip latency to `eval/results.md`.
"""

from __future__ import annotations

import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from faker import Faker
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from download_data import download_all  # noqa: E402

from scans.dicom_scrub import extract_dicom_frames  # noqa: E402
from scans.media import (  # noqa: E402
    burn_redaction_boxes_mp4,
    extract_sampled_frames,
    render_frames_to_mp4,
)
from scans.ocr import (  # noqa: E402
    box_coverage_ratio,
    box_intersects_any,
    detect_burned_in_text_boxes,
)

RESULTS_PATH = Path(__file__).resolve().parent / "results.md"
SEED = 20261125
NUM_CLIPS = 30
FRAMES_PER_CLIP = 45
CLIP_W, CLIP_H = 640, 480


def _load_public_bmode_patches() -> list[np.ndarray]:
    """Load real B-mode ultrasound center crops from verified open-licensed files."""
    sample_paths = download_all()
    patches: list[np.ndarray] = []
    for p in sample_paths:
        if p.suffix.lower() == ".dcm":
            frames = extract_dicom_frames(p.read_bytes())
        elif p.suffix.lower() == ".mp4":
            frames = extract_sampled_frames(p, max_frames=6)
        elif p.suffix.lower() in {".jpg", ".png"}:
            arr = np.asarray(Image.open(p).convert("RGB"), dtype=np.uint8)
            frames = [arr]
        else:
            continue

        for f in frames:
            fh, fw, _ = f.shape
            # Crop interior 65% B-mode anatomy sector so pre-existing edge rulers don't pollute GT
            y1, y2 = int(fh * 0.18), int(fh * 0.84)
            x1, x2 = int(fw * 0.16), int(fw * 0.84)
            crop = Image.fromarray(f[y1:y2, x1:x2]).resize(
                (420, 310), resample=Image.Resampling.BILINEAR
            )
            patches.append(np.asarray(crop, dtype=np.uint8))
    return patches


def _synthesize_benchmark_clip(
    *,
    clip_idx: int,
    patches: list[np.ndarray],
    fake: Faker,
    rng: np.random.Generator,
) -> tuple[list[np.ndarray], list[dict[str, float]], str]:
    tiers = [
        ("high", (225, 250)),
        ("medium", (175, 215)),
        ("low", (145, 174)),
    ]
    tier_name, (fg_lo, fg_hi) = tiers[clip_idx % len(tiers)]
    font_size = [14, 16, 19][clip_idx % 3]
    font = ImageFont.load_default(size=font_size)

    patient_line = f"PT: {fake.last_name().upper()}, {fake.first_name().upper()}"
    dob_str = fake.date_of_birth(minimum_age=19, maximum_age=88).isoformat()
    mrn_dob_line = f"MRN {fake.numerify('#######')}  DOB {dob_str}"
    inst_line = f"POCUS-{fake.bothify('??##').upper()}  DEPTH 12CM"

    zones = [
        [(18, 12), (18, 36), (370, 448)],
        [(310, 12), (310, 36), (18, 448)],
        [(18, 14), (350, 14), (18, 446)],
    ][clip_idx % 3]

    texts = [patient_line, mrn_dob_line, inst_line]
    fg_values = [int(rng.integers(fg_lo, fg_hi + 1)) for _ in texts]

    base_idx = (clip_idx * 2) % len(patches)
    gt_boxes: list[dict[str, float]] = []
    frames: list[np.ndarray] = []

    for f_idx in range(FRAMES_PER_CLIP):
        canvas = np.full((CLIP_H, CLIP_W, 3), 12, dtype=np.uint8)
        patch = patches[(base_idx + (f_idx % 3)) % len(patches)]
        # Subtle frame-to-frame B-mode jitter + speckle variation simulating live cine loop
        dy = int((f_idx % 5) - 2)
        noise = rng.integers(-8, 9, size=patch.shape, dtype=np.int16)
        live_sector = np.clip(patch.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        canvas[85 + dy : 85 + dy + 310, 110 : 110 + 420] = live_sector

        img = Image.fromarray(canvas)
        draw = ImageDraw.Draw(img)
        for (tx, ty), text, fg in zip(zones, texts, fg_values, strict=True):
            bbox = draw.textbbox((tx, ty), text, font=font)
            draw.text((tx, ty), text, fill=(fg, fg, fg), font=font)
            if f_idx == 0:
                gt_boxes.append(
                    {
                        "x": bbox[0] / CLIP_W,
                        "y": bbox[1] / CLIP_H,
                        "width": (bbox[2] - bbox[0]) / CLIP_W,
                        "height": (bbox[3] - bbox[1]) / CLIP_H,
                    }
                )
        frames.append(np.asarray(img, dtype=np.uint8))

    return frames, gt_boxes, tier_name


def main() -> int:
    Faker.seed(SEED)
    fake = Faker()
    fake.seed_instance(SEED)
    rng = np.random.default_rng(SEED)

    patches = _load_public_bmode_patches()

    total_gt = 0
    recalled_gt = 0
    total_pred = 0
    precise_pred = 0

    tier_stats: dict[str, dict[str, int]] = {
        "high": {"gt": 0, "tp_gt": 0, "pred": 0, "tp_pred": 0},
        "medium": {"gt": 0, "tp_gt": 0, "pred": 0, "tp_pred": 0},
        "low": {"gt": 0, "tp_gt": 0, "pred": 0, "tp_pred": 0},
    }

    clip_total_ms: list[float] = []
    ocr_only_ms: list[float] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        # Measure single-frame OCR cost once to compute naive 45-frame baseline
        sample_frames, _, _ = _synthesize_benchmark_clip(
            clip_idx=0, patches=patches, fake=fake, rng=rng
        )
        t_single = time.perf_counter()
        detect_burned_in_text_boxes([sample_frames[0]])
        single_frame_ocr_ms = (time.perf_counter() - t_single) * 1000.0

        # Reset RNG/Faker so the 30-clip loop is 100% deterministic
        fake.seed_instance(SEED)
        rng = np.random.default_rng(SEED)

        for idx in range(NUM_CLIPS):
            frames, gt_boxes, tier = _synthesize_benchmark_clip(
                clip_idx=idx, patches=patches, fake=fake, rng=rng
            )
            src_mp4 = tmp / f"clip_{idx:02d}_src.mp4"
            out_mp4 = tmp / f"clip_{idx:02d}_redacted.mp4"
            render_frames_to_mp4(frames, src_mp4, fps=15)

            t0 = time.perf_counter()
            sampled = extract_sampled_frames(src_mp4, max_frames=5)
            t_ocr0 = time.perf_counter()
            pred_boxes = detect_burned_in_text_boxes(sampled)
            t_ocr1 = time.perf_counter()
            burn_redaction_boxes_mp4(src_mp4, out_mp4, pred_boxes)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            clip_total_ms.append(elapsed_ms)
            ocr_only_ms.append((t_ocr1 - t_ocr0) * 1000.0)

            for g in gt_boxes:
                total_gt += 1
                tier_stats[tier]["gt"] += 1
                if box_coverage_ratio(g, pred_boxes) >= 0.80:
                    recalled_gt += 1
                    tier_stats[tier]["tp_gt"] += 1

            for p in pred_boxes:
                total_pred += 1
                tier_stats[tier]["pred"] += 1
                if box_intersects_any(p, gt_boxes):
                    precise_pred += 1
                    tier_stats[tier]["tp_pred"] += 1

    recall = recalled_gt / total_gt if total_gt else 0.0
    precision = precise_pred / total_pred if total_pred else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    mean_ms = statistics.mean(clip_total_ms)
    median_ms = statistics.median(clip_total_ms)
    p95_ms = sorted(clip_total_ms)[int(0.95 * (len(clip_total_ms) - 1))]
    mean_ocr_ms = statistics.mean(ocr_only_ms)
    naive_45f_ocr_ms = single_frame_ocr_ms * FRAMES_PER_CLIP
    ocr_speedup = naive_45f_ocr_ms / mean_ocr_ms if mean_ocr_ms > 0 else 1.0

    lines = [
        "# ScanLog Burned-in PHI Redactor Evaluation (`eval/results.md`)",
        "",
        "> **Portfolio project. Synthetic and public data only. Not for clinical use.**",
        "",
        "## Reproduction Command",
        "",
        "```bash",
        "make eval",
        "# Equivalent to: uv run --project backend python eval/run_eval.py",
        "```",
        "",
        "## Benchmark Design",
        "",
        (
            f"- **Clips evaluated:** `{NUM_CLIPS}` multi-frame H.264 ultrasound cine loops "
            f"(`{FRAMES_PER_CLIP}` frames/clip = `{NUM_CLIPS * FRAMES_PER_CLIP}` total frames "
            f"at `{CLIP_W}x{CLIP_H}`)."
        ),
        f"- **Deterministic seed:** `{SEED}` (`Faker` + `numpy.random.default_rng`).",
        (
            "- **Underlying ultrasound imagery:** Real public B-mode ultrasound anatomy from "
            "`pydicom-data` (`MIT`) and `jannisborn/covid19_ultrasound` (`CC-BY-4.0` allowlisted "
            "subset; see [`DATA_SOURCES.md`](../DATA_SOURCES.md))."
        ),
        (
            "- **Synthetic PHI ground truth:** `90` burned-in PHI text lines (`3` per clip: "
            "Patient Name, MRN + DOB, and Probe/Site Header) across 3 contrast tiers "
            "(`high: 225–250`, `medium: 175–215`, `low: 145–174`), 3 font sizes "
            "(`14px`, `16px`, `19px`), and 4 screen corners/margins."
        ),
        "- **Metric definitions:**",
        (
            "  - **PHI Region Recall:** Fraction of ground-truth PHI lines with `>= 80%` pixel "
            "area covered by predicted `RedactionBox` regions."
        ),
        (
            "  - **Box Precision:** Fraction of predicted `RedactionBox` regions intersecting "
            "genuine ground-truth text (vs false positives on B-mode speckle)."
        ),
        "",
        "## Overall Summary Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        (
            f"| **PHI Region Recall** | **{recall * 100:.1f}%** "
            f"(`{recalled_gt} / {total_gt}` PHI lines covered) |"
        ),
        (
            f"| **Redaction Box Precision** | **{precision * 100:.1f}%** "
            f"(`{precise_pred} / {total_pred}` predicted boxes on true text) |"
        ),
        f"| **F1 Score** | **{f1 * 100:.1f}%** |",
        (
            f"| **Mean End-to-End Pipeline Time / Clip** | **{mean_ms:.0f} ms** "
            "(extract + temporal-median OCR + FFmpeg H.264 re-encode) |"
        ),
        f"| **Median (p50) Pipeline Time / Clip** | **{median_ms:.0f} ms** |",
        f"| **p95 Pipeline Time / Clip** | **{p95_ms:.0f} ms** |",
        (
            f"| **Mean Static-Overlay OCR Stage Time** | **{mean_ocr_ms:.0f} ms / clip** "
            f"vs ~`{naive_45f_ocr_ms:.0f} ms` naive per-frame OCR "
            f"(**`{ocr_speedup:.1f}x` speedup**) |"
        ),
        "",
        "## Breakdown by Contrast Tier",
        "",
        "| Contrast Tier | Luminance Range (0–255) | Recall | Precision |",
        "|---|---|---|---|",
    ]

    for tier, label in [
        ("high", "225–250 (Crisp White)"),
        ("medium", "175–215 (Standard Gray)"),
        ("low", "145–174 (Faint / Dim Gain)"),
    ]:
        st = tier_stats[tier]
        t_rec = (st["tp_gt"] / st["gt"] * 100.0) if st["gt"] else 0.0
        t_prec = (st["tp_pred"] / st["pred"] * 100.0) if st["pred"] else 0.0
        lines.append(
            f"| **{tier.capitalize()}** | `{label}` | `{t_rec:.1f}%` (`{st['tp_gt']}/{st['gt']}`) "
            f"| `{t_prec:.1f}%` (`{st['tp_pred']}/{st['pred']}`) |"
        )

    lines.extend(
        [
            "",
            "## Why Quarantine-Until-Confirmed Still Matters (`ADR-0004`)",
            "",
            (
                "Even high automated recall is never treated as clinical-grade perfection without "
                "human verification. Every uploaded clip in ScanLog remains **quarantined** (zero "
                "learner playback URLs issued) until an assigned Reviewer or Program Director "
                "visually inspects the candidate redaction boxes in the canvas editor and "
                "explicitly confirms sign-off."
            ),
            "",
        ]
    )

    RESULTS_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Benchmark complete -> {RESULTS_PATH}\n"
        f"  Recall: {recall * 100:.1f}% ({recalled_gt}/{total_gt}) | "
        f"Precision: {precision * 100:.1f}% ({precise_pred}/{total_pred}) | "
        f"F1: {f1 * 100:.1f}% | Mean clip time: {mean_ms:.0f} ms ({ocr_speedup:.1f}x OCR speedup)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
