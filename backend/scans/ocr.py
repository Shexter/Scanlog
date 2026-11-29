"""Static-overlay Tesseract OCR burned-in text detector & geometric helpers (ADR-0005)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pytesseract
from PIL import Image, ImageOps

# pytesseract kills the tesseract process and raises RuntimeError past this many seconds.
TESSERACT_TIMEOUT_S = 60


def _preprocess_for_ocr(frame_rgb: np.ndarray, *, high_gain: bool = False) -> Image.Image:
    """Convert dark-background ultrasound frame into 2x dark-on-white image for Tesseract."""
    h, w, _ = frame_rgb.shape
    gray = np.dot(frame_rgb[..., :3], [0.299, 0.587, 0.114]).astype(np.float32)

    if high_gain:
        lo, hi = float(np.percentile(gray, 60)), float(np.percentile(gray, 99.5))
        denom = max(30.0, hi - lo)
        stretched = np.clip((gray - lo) / denom * 255.0, 0.0, 255.0).astype(np.uint8)
        stretched = np.where(stretched >= 155, 255, 0).astype(np.uint8)
        pil_gray = Image.fromarray(255 - stretched, mode="L")
    else:
        base_gray = Image.fromarray(gray.astype(np.uint8), mode="L")
        pil_gray = ImageOps.invert(ImageOps.autocontrast(base_gray, cutoff=0.2))

    return pil_gray.resize((w * 2, h * 2), resample=Image.Resampling.BICUBIC)


def _extract_raw_word_boxes(
    frame_rgb: np.ndarray,
    *,
    high_gain: bool = False,
) -> list[dict[str, float]]:
    h, w, _ = frame_rgb.shape
    scaled_w, scaled_h = float(w * 2), float(h * 2)
    pil_img = _preprocess_for_ocr(frame_rgb, high_gain=high_gain)

    data = pytesseract.image_to_data(
        pil_img,
        config="--oem 3 --psm 11",
        output_type=pytesseract.Output.DICT,
        timeout=TESSERACT_TIMEOUT_S,
    )

    words: list[dict[str, float]] = []
    n = len(data.get("text", []))
    for i in range(n):
        raw_text = str(data["text"][i]).strip()
        if not raw_text:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            continue

        alnum_count = sum(ch.isalnum() for ch in raw_text)
        min_conf = 72.0 if high_gain else 55.0
        if conf < min_conf or alnum_count == 0:
            continue
        # Reject isolated 1-2 char speckle noise unless crisp high-confidence token
        if alnum_count == 1 and conf < 86.0:
            continue
        if alnum_count == 2 and conf < 68.0:
            continue

        bw = float(data["width"][i]) / scaled_w
        bh = float(data["height"][i]) / scaled_h
        if bw < 0.010 or bh < 0.012 or bh > 0.16:
            continue

        bx = float(data["left"][i]) / scaled_w
        by = float(data["top"][i]) / scaled_h
        words.append(
            {
                "x": bx,
                "y": by,
                "width": bw,
                "height": bh,
                "confidence": round(min(1.0, conf / 100.0), 3),
            }
        )
    return words


def _merge_boxes(
    boxes: list[dict[str, float]],
    *,
    pad_x: float = 0.008,
    pad_y: float = 0.006,
) -> list[dict[str, float]]:
    """Merge horizontally adjacent words on the same baseline and overlapping multi-pass boxes."""
    if not boxes:
        return []

    padded: list[dict[str, float]] = []
    for b in boxes:
        x1 = max(0.0, b["x"] - pad_x)
        y1 = max(0.0, b["y"] - pad_y)
        x2 = min(1.0, b["x"] + b["width"] + pad_x)
        y2 = min(1.0, b["y"] + b["height"] + pad_y)
        padded.append(
            {
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "confidence": b.get("confidence", 0.9),
            }
        )

    changed = True
    while changed:
        changed = False
        merged: list[dict[str, float]] = []
        used = [False] * len(padded)
        for i in range(len(padded)):
            if used[i]:
                continue
            cur = dict(padded[i])
            for j in range(i + 1, len(padded)):
                if used[j]:
                    continue
                other = padded[j]
                cur_h = cur["y2"] - cur["y1"]
                oth_h = other["y2"] - other["y1"]
                v_overlap = min(cur["y2"], other["y2"]) - max(cur["y1"], other["y1"])
                h_gap = max(cur["x1"], other["x1"]) - min(cur["x2"], other["x2"])

                same_line = v_overlap >= 0.35 * min(cur_h, oth_h) and h_gap <= 2.8 * max(
                    cur_h, oth_h
                )
                intersects = v_overlap > 0 and h_gap <= 0
                if same_line or intersects:
                    cur["x1"] = min(cur["x1"], other["x1"])
                    cur["y1"] = min(cur["y1"], other["y1"])
                    cur["x2"] = max(cur["x2"], other["x2"])
                    cur["y2"] = max(cur["y2"], other["y2"])
                    cur["confidence"] = max(cur["confidence"], other["confidence"])
                    used[j] = True
                    changed = True
            merged.append(cur)
        padded = merged

    return [
        {
            "x": round(m["x1"], 4),
            "y": round(m["y1"], 4),
            "width": round(max(0.002, m["x2"] - m["x1"]), 4),
            "height": round(max(0.002, m["y2"] - m["y1"]), 4),
            "confidence": round(m["confidence"], 3),
        }
        for m in sorted(padded, key=lambda item: (item["y1"], item["x1"]))
    ]


def detect_burned_in_text_boxes(frames: Sequence[np.ndarray]) -> list[dict[str, Any]]:
    """Detect stationary & dynamic burned-in text boxes across sampled ultrasound keyframes."""
    if not frames:
        return []

    stack = np.stack(frames, axis=0)
    median_frame = np.median(stack, axis=0).astype(np.uint8)

    raw_boxes = _extract_raw_word_boxes(median_frame, high_gain=False)
    raw_boxes.extend(_extract_raw_word_boxes(median_frame, high_gain=True))

    # If dynamic overlay differs noticeably on frame 0 (e.g. ticking clock), inspect frame 0 too
    if len(frames) > 1:
        diff = np.abs(frames[0].astype(np.int16) - median_frame.astype(np.int16))
        if int(diff.max()) > 40:
            raw_boxes.extend(_extract_raw_word_boxes(frames[0], high_gain=False))

    return _merge_boxes(raw_boxes)


def box_coverage_ratio(
    gt_box: Mapping[str, float],
    pred_boxes: Sequence[Mapping[str, Any]],
    *,
    grid_steps: int = 40,
) -> float:
    """Compute fraction (`0.0..1.0`) of `gt_box` area covered by the union of `pred_boxes`."""
    gx1, gy1 = float(gt_box["x"]), float(gt_box["y"])
    gx2, gy2 = gx1 + float(gt_box["width"]), gy1 + float(gt_box["height"])
    if gx2 <= gx1 or gy2 <= gy1 or not pred_boxes:
        return 0.0

    xs = np.linspace(gx1, gx2, num=grid_steps, endpoint=False) + (gx2 - gx1) / (2 * grid_steps)
    ys = np.linspace(gy1, gy2, num=grid_steps, endpoint=False) + (gy2 - gy1) / (2 * grid_steps)
    grid_x, grid_y = np.meshgrid(xs, ys)
    covered = np.zeros_like(grid_x, dtype=bool)

    for p in pred_boxes:
        px1, py1 = float(p["x"]), float(p["y"])
        px2, py2 = px1 + float(p["width"]), py1 + float(p["height"])
        covered |= (grid_x >= px1) & (grid_x <= px2) & (grid_y >= py1) & (grid_y <= py2)

    return float(covered.mean())


def box_intersects_any(
    pred_box: Mapping[str, Any],
    gt_boxes: Sequence[Mapping[str, float]],
) -> bool:
    """Return True if `pred_box` overlaps at least one ground-truth overlay rectangle."""
    px1, py1 = float(pred_box["x"]), float(pred_box["y"])
    px2, py2 = px1 + float(pred_box["width"]), py1 + float(pred_box["height"])
    for g in gt_boxes:
        gx1, gy1 = float(g["x"]), float(g["y"])
        gx2, gy2 = gx1 + float(g["width"]), gy1 + float(g["height"])
        if min(px2, gx2) > max(px1, gx1) and min(py2, gy2) > max(py1, gy1):
            return True
    return False
