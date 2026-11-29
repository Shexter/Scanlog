"""Failure paths and PHI hardening for the de-identification pipeline (external review feedback)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from scans import media, ocr, tasks
from scans.media import burn_redaction_boxes_mp4, render_frames_to_mp4
from scans.models import Clip
from scans.storage import object_exists, put_object_bytes
from tests.factories import ScanTypeFactory, UserFactory
from tests.test_ocr_and_eval import _render_phi_ultrasound_frames

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _make_clip(**kwargs: Any) -> Clip:
    return Clip.objects.create(
        learner=UserFactory(),
        scan_type=ScanTypeFactory(),
        media_format=Clip.MediaFormat.MP4,
        **kwargs,
    )


def _format_tags(mp4: Path) -> dict[str, str]:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(mp4)],
        check=True,
        capture_output=True,
        text=True,
    )
    return dict(json.loads(proc.stdout).get("format", {}).get("tags", {}))


@pytest.mark.parametrize("boxes", [[], [{"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2}]])
def test_redacted_mp4_drops_container_metadata(tmp_path: Path, boxes: list[dict]) -> None:
    plain = tmp_path / "plain.mp4"
    render_frames_to_mp4([np.full((64, 64, 3), 120, dtype=np.uint8)] * 3, plain)
    tagged = tmp_path / "tagged.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(plain), "-c", "copy"]
        + ["-metadata", "title=DOE^JANE MRN 1234567", "-metadata", "comment=Acme US-9000"]
        + [str(tagged)],
        check=True,
    )
    assert "title" in _format_tags(tagged)

    out = tmp_path / "redacted.mp4"
    burn_redaction_boxes_mp4(tagged, out, boxes)
    tags = _format_tags(out)
    assert "title" not in tags
    assert "comment" not in tags


@pytest.mark.django_db
def test_apply_redaction_fails_clip_when_source_mp4_missing(settings: Any, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path
    settings.USE_S3 = False
    clip = _make_clip()

    with pytest.raises(FileNotFoundError):
        tasks.apply_redaction(str(clip.id))
    clip.refresh_from_db()
    assert clip.pipeline_status == Clip.PipelineStatus.FAILED
    assert "FileNotFoundError" in clip.pipeline_error
    assert not clip.redacted_key


@pytest.mark.django_db
def test_ffmpeg_failure_on_corrupt_source_marks_clip_failed(settings: Any, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path
    settings.USE_S3 = False
    clip = _make_clip()
    put_object_bytes(tasks._source_mp4_key(str(clip.id)), b"not an mp4 at all")
    clip.redaction_boxes.create(x=0.1, y=0.1, width=0.2, height=0.2)

    with pytest.raises(subprocess.CalledProcessError):
        tasks.apply_redaction(str(clip.id))
    clip.refresh_from_db()
    assert clip.pipeline_status == Clip.PipelineStatus.FAILED


@pytest.mark.django_db
def test_ocr_crash_marks_clip_failed(
    settings: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.MEDIA_ROOT = tmp_path
    settings.USE_S3 = False
    clip = _make_clip()
    src = tmp_path / "src.mp4"
    render_frames_to_mp4([np.full((64, 64, 3), 90, dtype=np.uint8)] * 3, src)
    put_object_bytes(tasks._source_mp4_key(str(clip.id)), src.read_bytes())

    def _boom(_frames: Any) -> list:
        raise RuntimeError("tesseract exploded")

    monkeypatch.setattr(tasks, "detect_burned_in_text_boxes", _boom)
    with pytest.raises(RuntimeError):
        tasks.detect_burned_in_text(str(clip.id))
    clip.refresh_from_db()
    assert clip.pipeline_status == Clip.PipelineStatus.FAILED
    assert "tesseract exploded" in clip.pipeline_error


def test_media_subprocesses_are_killed_after_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(media, "SUBPROCESS_TIMEOUT_S", 0.2)
    with pytest.raises(subprocess.TimeoutExpired):
        media._run(["sleep", "5"])


def test_tesseract_calls_carry_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def _fake_image_to_data(*_args: Any, **kwargs: Any) -> dict:
        seen.update(kwargs)
        return {"text": []}

    monkeypatch.setattr(ocr.pytesseract, "image_to_data", _fake_image_to_data)
    ocr.detect_burned_in_text_boxes([np.zeros((40, 40, 3), dtype=np.uint8)])
    assert seen.get("timeout") == ocr.TESSERACT_TIMEOUT_S > 0


@pytest.mark.django_db
def test_post_redaction_ocr_flags_residual_text(settings: Any, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path
    settings.USE_S3 = False
    frames, gt_boxes = _render_phi_ultrasound_frames(num_frames=6)
    src = tmp_path / "phi.mp4"
    render_frames_to_mp4(frames, src, fps=10)

    clip = _make_clip()
    put_object_bytes(tasks._source_mp4_key(str(clip.id)), src.read_bytes())

    # No boxes -> PHI survives the burn -> verifier must flag it.
    tasks.apply_redaction(str(clip.id))
    clip.refresh_from_db()
    assert clip.residual_text_detected is True

    # Generous ground-truth boxes -> nothing readable remains.
    for g in gt_boxes:
        clip.redaction_boxes.create(
            x=max(0.0, g["x"] - 0.02),
            y=max(0.0, g["y"] - 0.02),
            width=min(1.0, g["width"] + 0.04),
            height=min(1.0, g["height"] + 0.04),
        )
    tasks.apply_redaction(str(clip.id))
    clip.refresh_from_db()
    assert clip.residual_text_detected is False


@pytest.mark.django_db
def test_retention_purge_isolates_per_clip_failures(
    settings: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.MEDIA_ROOT = tmp_path
    settings.USE_S3 = False
    bad = _make_clip(raw_key="quarantine/raw/bad.mp4", redaction_status="confirmed")
    good = _make_clip(raw_key="quarantine/raw/good.mp4", redaction_status="confirmed")
    put_object_bytes(good.raw_key, b"x")

    real_delete = tasks.delete_object

    def _flaky_delete(key: str) -> None:
        if key == bad.raw_key:
            raise OSError("storage hiccup")
        real_delete(key)

    monkeypatch.setattr(tasks, "delete_object", _flaky_delete)
    assert tasks.purge_confirmed_raw_media() == 1

    bad.refresh_from_db()
    good.refresh_from_db()
    assert bad.raw_purged_at is None  # retried on the next Beat run
    assert good.raw_purged_at is not None
    assert not object_exists(good.raw_key)


def test_production_settings_refuse_default_secret_key() -> None:
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SECRET_KEY"}
    env.update(DJANGO_DEBUG="false", DJANGO_SETTINGS_MODULE="config.settings")
    proc = subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "DJANGO_SECRET_KEY" in proc.stderr
