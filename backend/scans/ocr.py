"""Burned-in text OCR detection interface (expanded with static-overlay clustering in M5)."""

from __future__ import annotations

from typing import Any

import numpy as np


def detect_burned_in_text_boxes(frames: list[np.ndarray]) -> list[dict[str, Any]]:
    """Return normalized `{x, y, width, height, confidence}` boxes across sampled keyframes.

    Milestone M4 wires this interface into the Celery pipeline; Milestone M5 lands
    multi-scale Tesseract OCR + IoU static-overlay box clustering and `eval/` metrics.
    """
    if not frames:
        return []
    return []
