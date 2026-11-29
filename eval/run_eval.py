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


STRESS_CLIPS_PER_SUITE = 10
STRESS_SUITES = {
    "ticking_clock": "Clock (HH:MM:SS) + frame counter that change every frame, fixed position",
    "transient_label": "Caliper label visible on only 6 consecutive frames out of 45",
    "rotated_90": "Patient name drawn vertically along the left edge",
    "tiny_font": "9 px font (below the 14-19 px headline range)",
    "over_anatomy": "Text drawn on the B-mode sector instead of the dark margin",
}


def _draw_line(
    img: Image.Image,
    text: str,
    xy: tuple[int, int],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fg: int,
    *,
    rotate: bool = False,
) -> tuple[int, int, int, int]:
    """Draw `text` at `xy` (optionally rotated 90 deg) and return its pixel bbox."""
    if not rotate:
        draw = ImageDraw.Draw(img)
        bbox = draw.textbbox(xy, text, font=font)
        draw.text(xy, text, fill=(fg, fg, fg), font=font)
        return (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
    probe = ImageDraw.Draw(img).textbbox((0, 0), text, font=font)
    mask = Image.new("L", (int(probe[2]) + 2, int(probe[3]) + 2), 0)
    ImageDraw.Draw(mask).text((0, 0), text, fill=255, font=font)
    mask = mask.rotate(90, expand=True)
    img.paste((fg, fg, fg), xy, mask)
    tight = mask.getbbox() or (0, 0, mask.width, mask.height)
    return (xy[0] + tight[0], xy[1] + tight[1], xy[0] + tight[2], xy[1] + tight[3])


def _union(boxes: list[tuple[int, int, int, int]]) -> dict[str, float]:
    x1, y1 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x2, y2 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    return {
        "x": x1 / CLIP_W,
        "y": y1 / CLIP_H,
        "width": (x2 - x1) / CLIP_W,
        "height": (y2 - y1) / CLIP_H,
    }


def _synthesize_stress_clip(
    *,
    suite: str,
    clip_idx: int,
    patches: list[np.ndarray],
    fake: Faker,
    rng: np.random.Generator,
) -> tuple[list[np.ndarray], list[dict[str, float]]]:
    """One clip whose PHI lines are ALL stress lines for `suite` (GT = union bbox over frames)."""
    font = ImageFont.load_default(size=9 if suite == "tiny_font" else 16)
    fg = int(rng.integers(200, 241))
    name = f"PT: {fake.last_name().upper()}, {fake.first_name().upper()}"
    mrn = f"MRN {fake.numerify('#######')}"
    clock_start = int(rng.integers(0, 3600 * 24))
    show_from = int(rng.integers(0, FRAMES_PER_CLIP - 6))
    label = f"D1 {rng.uniform(0.5, 9.9):.2f} cm"

    line_boxes: dict[str, list[tuple[int, int, int, int]]] = {}
    frames: list[np.ndarray] = []
    base_idx = (clip_idx * 2) % len(patches)
    for f_idx in range(FRAMES_PER_CLIP):
        canvas = np.full((CLIP_H, CLIP_W, 3), 12, dtype=np.uint8)
        patch = patches[(base_idx + (f_idx % 3)) % len(patches)]
        noise = rng.integers(-8, 9, size=patch.shape, dtype=np.int16)
        canvas[85 : 85 + 310, 110 : 110 + 420] = np.clip(
            patch.astype(np.int16) + noise, 0, 255
        ).astype(np.uint8)
        img = Image.fromarray(canvas)

        lines: list[tuple[str, str, tuple[int, int], bool]] = []
        if suite == "ticking_clock":
            t = clock_start + f_idx // 15  # 15 fps -> seconds tick
            clock = f"{t // 3600 % 24:02d}:{t // 60 % 60:02d}:{t % 60:02d}"
            lines += [("clock", clock, (540, 12), False)]
            lines += [("frame", f"FRAME {f_idx + 1:03d}/{FRAMES_PER_CLIP}", (500, 448), False)]
        elif suite == "transient_label":
            if show_from <= f_idx < show_from + 6:
                lines += [("label", label, (380, 360), False)]
        elif suite == "rotated_90":
            lines += [("name", name, (8, 120), True)]
        elif suite == "tiny_font":
            lines += [("name", name, (18, 12), False), ("mrn", mrn, (18, 26), False)]
        elif suite == "over_anatomy":
            lines += [
                ("name", name, (150, 160), False),
                ("mrn", mrn, (150, 300), False),
            ]

        for key, text, xy, rot in lines:
            line_boxes.setdefault(key, []).append(_draw_line(img, text, xy, font, fg, rotate=rot))
        frames.append(np.asarray(img, dtype=np.uint8))

    return frames, [_union(b) for b in line_boxes.values()]


def _run_clip(
    frames: list[np.ndarray], tmp: Path, tag: str
) -> tuple[list[dict], bool, float, float]:
    """Sample -> OCR -> burn -> post-redaction OCR; returns (boxes, flagged, total_ms, ocr_ms)."""
    src_mp4 = tmp / f"{tag}_src.mp4"
    out_mp4 = tmp / f"{tag}_redacted.mp4"
    render_frames_to_mp4(frames, src_mp4, fps=15)
    t0 = time.perf_counter()
    sampled = extract_sampled_frames(src_mp4, max_frames=5)
    t_ocr0 = time.perf_counter()
    pred_boxes = detect_burned_in_text_boxes(sampled)
    t_ocr1 = time.perf_counter()
    burn_redaction_boxes_mp4(src_mp4, out_mp4, pred_boxes)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    # Same check `apply_redaction` runs in production (not counted in latency above).
    flagged = bool(detect_burned_in_text_boxes(extract_sampled_frames(out_mp4, max_frames=5)))
    return pred_boxes, flagged, elapsed_ms, (t_ocr1 - t_ocr0) * 1000.0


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
    # Post-redaction verifier: missed lines whose clip got flagged, and false alarms.
    missed_lines = missed_flagged = clean_clips = clean_flagged = 0
    stress_rows: list[tuple[str, int, int, int, int]] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for idx in range(NUM_CLIPS):
            frames, gt_boxes, tier = _synthesize_benchmark_clip(
                clip_idx=idx, patches=patches, fake=fake, rng=rng
            )
            pred_boxes, flagged, elapsed_ms, ocr_ms = _run_clip(frames, tmp, f"clip_{idx:02d}")
            clip_total_ms.append(elapsed_ms)
            ocr_only_ms.append(ocr_ms)
            clean_clip = True

            for g in gt_boxes:
                total_gt += 1
                tier_stats[tier]["gt"] += 1
                if box_coverage_ratio(g, pred_boxes) >= 0.80:
                    recalled_gt += 1
                    tier_stats[tier]["tp_gt"] += 1
                else:
                    clean_clip = False
                    missed_lines += 1
                    missed_flagged += int(flagged)
            if clean_clip:
                clean_clips += 1
                clean_flagged += int(flagged)

            for p in pred_boxes:
                total_pred += 1
                tier_stats[tier]["pred"] += 1
                if box_intersects_any(p, gt_boxes):
                    precise_pred += 1
                    tier_stats[tier]["tp_pred"] += 1

        for suite in STRESS_SUITES:
            s_gt = s_hit = s_missed = s_missed_flagged = 0
            for idx in range(STRESS_CLIPS_PER_SUITE):
                frames, gt_boxes = _synthesize_stress_clip(
                    suite=suite, clip_idx=idx, patches=patches, fake=fake, rng=rng
                )
                pred_boxes, flagged, _, _ = _run_clip(frames, tmp, f"{suite}_{idx:02d}")
                for g in gt_boxes:
                    s_gt += 1
                    if box_coverage_ratio(g, pred_boxes) >= 0.80:
                        s_hit += 1
                    else:
                        s_missed += 1
                        s_missed_flagged += int(flagged)
            stress_rows.append((suite, s_gt, s_hit, s_missed, s_missed_flagged))

    recall = recalled_gt / total_gt if total_gt else 0.0
    precision = precise_pred / total_pred if total_pred else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    mean_ms = statistics.mean(clip_total_ms)
    median_ms = statistics.median(clip_total_ms)
    p95_ms = sorted(clip_total_ms)[int(0.95 * (len(clip_total_ms) - 1))]
    mean_ocr_ms = statistics.mean(ocr_only_ms)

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
            f"(runs OCR on `5` sampled keyframes instead of all `{FRAMES_PER_CLIP}` frames) |"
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
            "## Post-Redaction Verifier (headline suite)",
            "",
            (
                "`apply_redaction` re-runs OCR on the burned output and sets "
                "`Clip.residual_text_detected` when it can still read text."
            ),
            "",
            "| Check | Result |",
            "|---|---|",
            (f"| Missed PHI lines whose clip was flagged | `{missed_flagged} / {missed_lines}` |"),
            (
                f"| Fully-redacted clips flagged anyway (false alarm) | "
                f"`{clean_flagged} / {clean_clips}` |"
            ),
            "",
            "## Stress Suites (not in the headline number)",
            "",
            (
                f"`{STRESS_CLIPS_PER_SUITE}` clips per suite, same seed, imagery and pipeline. "
                "Only the stress lines are scored. GT for a line that changes or moves is the "
                "union of its boxes across all frames."
            ),
            "",
            "| Suite | What it stresses | Recall | Missed lines flagged by verifier |",
            "|---|---|---|---|",
            *[
                (
                    f"| `{name}` | {STRESS_SUITES[name]} | "
                    f"`{(hit / gt * 100 if gt else 0):.1f}%` (`{hit}/{gt}`) | "
                    f"`{mf}/{m}` |"
                )
                for name, gt, hit, m, mf in stress_rows
            ],
            "",
            "## What This Benchmark Does Not Show",
            "",
            (
                "- **It is partly circular.** The PHI is synthetic, horizontal, static text that "
                "this repo draws itself, and the detector samples 5 keyframes because it assumes "
                "overlays are static. The headline recall holds for that setup only."
            ),
            (
                "- **No real scanner overlays.** Vendor fonts, anti-aliasing, compression "
                "artifacts and UI chrome from real devices are not represented."
            ),
            (
                "- **Known detector limits** (see stress suites): text that appears on few frames "
                "can fall between sampled keyframes; Tesseract runs in horizontal mode only, so "
                "rotated or curved text is weak; very small fonts and text drawn over speckle "
                "are below the tuned range."
            ),
            (
                "- **The verifier is not independent.** It is the same OCR on the same 5 "
                "keyframes, so it shares the detector's blind spots (transient, rotated, "
                "on-anatomy text) and mostly catches near-misses. It also false-alarms on speckle. "
                "Treat the flag as a hint for the reviewer, not as proof of a clean clip."
            ),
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
        f"F1: {f1 * 100:.1f}% | Mean clip time: {mean_ms:.0f} ms "
        f"(OCR on 5/{FRAMES_PER_CLIP} keyframes: {mean_ocr_ms:.0f} ms)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
