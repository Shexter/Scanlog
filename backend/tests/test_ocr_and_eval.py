"""Milestone M5 static-overlay Tesseract OCR detection and evaluation harness tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont
from rest_framework.test import APIClient

from accounts.models import User
from scans.media import extract_sampled_frames, render_frames_to_mp4
from scans.models import Clip, RedactionBox
from scans.ocr import box_coverage_ratio, detect_burned_in_text_boxes
from scans.tasks import detect_burned_in_text
from tests.factories import RedactionBoxFactory, ScanTypeFactory, UserFactory


def _render_phi_ultrasound_frames(
    *,
    num_frames: int = 6,
    width: int = 640,
    height: int = 480,
    overlays: list[tuple[str, tuple[int, int], int]] | None = None,
) -> tuple[list[np.ndarray], list[dict[str, float]]]:
    """Create moving B-mode speckle frames with stationary burned-in PHI text overlays."""
    rng = np.random.default_rng(42)
    if overlays is None:
        overlays = [
            ("PATIENT: ALEXANDRA CHEN", (18, 14), 235),
            ("MRN: 8492017  DOB: 1991-07-23", (18, 38), 210),
            ("UBC TEACHING HOSP  MI 0.8", (360, 446), 175),
        ]

    font = ImageFont.load_default(size=16)
    gt_boxes: list[dict[str, float]] = []
    frames: list[np.ndarray] = []

    for idx in range(num_frames):
        # Dark background + simulated moving ultrasound speckle fan in center
        canvas = np.full((height, width, 3), 14, dtype=np.uint8)
        speckle = rng.integers(35, 130, size=(280, 360), dtype=np.uint8)
        canvas[100:380, 140:500, 0] = speckle
        canvas[100:380, 140:500, 1] = speckle
        canvas[100:380, 140:500, 2] = speckle

        img = Image.fromarray(canvas)
        draw = ImageDraw.Draw(img)
        for text, (tx, ty), fg in overlays:
            bbox = draw.textbbox((tx, ty), text, font=font)
            draw.text((tx, ty), text, fill=(fg, fg, fg), font=font)
            if idx == 0:
                gt_boxes.append(
                    {
                        "x": bbox[0] / width,
                        "y": bbox[1] / height,
                        "width": (bbox[2] - bbox[0]) / width,
                        "height": (bbox[3] - bbox[1]) / height,
                    }
                )
        frames.append(np.asarray(img, dtype=np.uint8))

    return frames, gt_boxes


def test_static_overlay_ocr_detects_burned_in_phi_and_ignores_speckle() -> None:
    frames, gt_boxes = _render_phi_ultrasound_frames()
    predicted = detect_burned_in_text_boxes(frames)

    assert len(predicted) >= 2
    for gt in gt_boxes:
        assert box_coverage_ratio(gt, predicted) >= 0.85, f"Missed PHI box: {gt}"

    # Pure speckle frames with NO text must yield zero false-positive boxes
    clean_frames, _ = _render_phi_ultrasound_frames(overlays=[])
    assert detect_burned_in_text_boxes(clean_frames) == []


@pytest.mark.django_db
def test_uploaded_mp4_with_burned_in_phi_is_automatically_blacked_out(
    settings: Any,
    tmp_path: Path,
) -> None:
    settings.USE_S3 = False
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    learner = UserFactory(role=User.Role.LEARNER)
    scan_type = ScanTypeFactory(code="fast", name="FAST")

    frames, gt_boxes = _render_phi_ultrasound_frames(
        overlays=[("PATIENT: MARCUS VANCE  MRN: 7731902", (24, 18), 240)]
    )
    in_mp4 = tmp_path / "phi_input.mp4"
    render_frames_to_mp4(frames, in_mp4, fps=10)

    client = APIClient()
    client.force_authenticate(user=learner)
    res = client.post(
        "/api/clips/",
        {
            "scan_type": str(scan_type.id),
            "media_format": "mp4",
            "file": SimpleUploadedFile(
                "phi_input.mp4", in_mp4.read_bytes(), content_type="video/mp4"
            ),
        },
        format="multipart",
    )
    assert res.status_code == 201
    clip = Clip.objects.get(pk=res.json()["id"])
    assert clip.redaction_boxes.count() >= 1

    # Verify the burned-in PHI region in clean/redacted/<id>.mp4 is blacked out (< 15 luminance)
    redacted_frame = extract_sampled_frames(tmp_path / clip.redacted_key, max_frames=1)[0]
    gt = gt_boxes[0]
    h, w, _ = redacted_frame.shape
    region = redacted_frame[
        int(gt["y"] * h) : int((gt["y"] + gt["height"]) * h),
        int(gt["x"] * w) : int((gt["x"] + gt["width"]) * w),
    ]
    assert float(region.mean()) < 15.0

    # Retrying detect_burned_in_text must replace OCR boxes idempotently while keeping manual boxes
    RedactionBoxFactory(clip=clip, source=RedactionBox.Source.MANUAL, x=0.5, y=0.5)
    ocr_before = clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).count()
    detect_burned_in_text(str(clip.id))
    assert clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).count() == ocr_before
    assert clip.redaction_boxes.filter(source=RedactionBox.Source.MANUAL).count() == 1
