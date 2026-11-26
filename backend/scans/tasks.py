"""Five-stage Celery de-identification task chain + Celery Beat retention sweep (ADR-0003)."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

from celery import chain, shared_task
from django.utils import timezone

from .dicom_scrub import extract_dicom_frames, scrub_dicom_bytes
from .media import (
    burn_redaction_boxes_mp4,
    extract_sampled_frames,
    probe_video_metadata,
    render_frames_to_mp4,
)
from .models import Clip, RedactionBox
from .ocr import detect_burned_in_text_boxes
from .storage import delete_object, get_object_bytes, object_exists, put_object_bytes


def _source_mp4_key(clip_id: str) -> str:
    return f"quarantine/source/{clip_id}.mp4"


def _redacted_mp4_key(clip_id: str) -> str:
    return f"clean/redacted/{clip_id}.mp4"


def _fail_clip(clip: Clip, exc: Exception) -> None:
    clip.pipeline_status = Clip.PipelineStatus.FAILED
    clip.pipeline_error = f"{type(exc).__name__}: {exc}"
    clip.save(update_fields=["pipeline_status", "pipeline_error", "updated_at"])


@shared_task
def extract_frames(clip_id: str) -> str:
    """Stage 1: Normalize MP4 or DICOM into browser-playable H.264 source MP4 & probe geometry."""
    t0 = time.perf_counter()
    clip = Clip.objects.get(pk=clip_id)
    try:
        clip.pipeline_status = Clip.PipelineStatus.EXTRACTING
        clip.pipeline_error = ""
        clip.save(update_fields=["pipeline_status", "pipeline_error", "updated_at"])

        raw_bytes = get_object_bytes(clip.raw_key)
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            src_mp4 = tmp / "source.mp4"
            if clip.media_format == Clip.MediaFormat.DICOM:
                frames = extract_dicom_frames(raw_bytes)
                render_frames_to_mp4(frames, src_mp4, fps=10)
            else:
                src_mp4.write_bytes(raw_bytes)

            meta = probe_video_metadata(src_mp4)
            put_object_bytes(
                _source_mp4_key(clip_id), src_mp4.read_bytes(), content_type="video/mp4"
            )

        timings = dict(clip.pipeline_timings or {})
        timings["extract_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        clip.width = meta["width"]
        clip.height = meta["height"]
        clip.frame_count = meta["frame_count"]
        clip.duration_ms = meta["duration_ms"]
        clip.pipeline_timings = timings
        clip.save(
            update_fields=[
                "width",
                "height",
                "frame_count",
                "duration_ms",
                "pipeline_timings",
                "updated_at",
            ]
        )
        return clip_id
    except Exception as exc:
        _fail_clip(clip, exc)
        raise


@shared_task
def scrub_dicom_tags(clip_id: str) -> str:
    """Stage 2: Strip DICOM PS3.15 PHI attributes & overlays in-place inside `quarantine/raw/`."""
    t0 = time.perf_counter()
    clip = Clip.objects.get(pk=clip_id)
    try:
        clip.pipeline_status = Clip.PipelineStatus.SCRUBBING
        clip.save(update_fields=["pipeline_status", "updated_at"])

        if clip.media_format == Clip.MediaFormat.DICOM and object_exists(clip.raw_key):
            raw_bytes = get_object_bytes(clip.raw_key)
            scrubbed = scrub_dicom_bytes(raw_bytes)
            put_object_bytes(clip.raw_key, scrubbed, content_type="application/dicom")
            clip.dicom_tags_scrubbed = True

        timings = dict(clip.pipeline_timings or {})
        timings["scrub_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        clip.pipeline_timings = timings
        clip.save(update_fields=["dicom_tags_scrubbed", "pipeline_timings", "updated_at"])
        return clip_id
    except Exception as exc:
        _fail_clip(clip, exc)
        raise


@shared_task
def detect_burned_in_text(clip_id: str) -> str:
    """Stage 3: Sample keyframes and persist automated OCR `RedactionBox` detections."""
    t0 = time.perf_counter()
    clip = Clip.objects.get(pk=clip_id)
    try:
        clip.pipeline_status = Clip.PipelineStatus.DETECTING_OCR
        clip.save(update_fields=["pipeline_status", "updated_at"])

        src_bytes = get_object_bytes(_source_mp4_key(clip_id))
        with tempfile.TemporaryDirectory() as tmpdir:
            src_mp4 = Path(tmpdir) / "source.mp4"
            src_mp4.write_bytes(src_bytes)
            sampled_frames = extract_sampled_frames(src_mp4, max_frames=5)

        detected = detect_burned_in_text_boxes(sampled_frames)
        # Idempotent retry safety: replace only automated OCR boxes, preserving manual ones
        clip.redaction_boxes.filter(source=RedactionBox.Source.OCR).delete()
        RedactionBox.objects.bulk_create(
            [
                RedactionBox(
                    clip=clip,
                    x=b["x"],
                    y=b["y"],
                    width=b["width"],
                    height=b["height"],
                    source=RedactionBox.Source.OCR,
                    confidence=b.get("confidence", 0.9),
                )
                for b in detected
            ]
        )

        timings = dict(clip.pipeline_timings or {})
        timings["ocr_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        clip.pipeline_timings = timings
        clip.save(update_fields=["pipeline_timings", "updated_at"])
        return clip_id
    except Exception as exc:
        _fail_clip(clip, exc)
        raise


@shared_task
def apply_redaction(clip_id: str) -> str:
    """Stage 4: Render blacked-out MP4 (`clean/redacted/<clip_id>.mp4`) across all frames."""
    t0 = time.perf_counter()
    clip = Clip.objects.get(pk=clip_id)
    try:
        clip.pipeline_status = Clip.PipelineStatus.APPLYING_REDACTION
        clip.save(update_fields=["pipeline_status", "updated_at"])

        src_key = _source_mp4_key(clip_id)
        if not object_exists(src_key):
            return clip_id

        src_bytes = get_object_bytes(src_key)
        boxes = list(clip.redaction_boxes.values("x", "y", "width", "height"))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            src_mp4 = tmp / "source.mp4"
            out_mp4 = tmp / "redacted.mp4"
            src_mp4.write_bytes(src_bytes)
            burn_redaction_boxes_mp4(src_mp4, out_mp4, boxes)
            redacted_key = _redacted_mp4_key(clip_id)
            put_object_bytes(redacted_key, out_mp4.read_bytes(), content_type="video/mp4")

        timings = dict(clip.pipeline_timings or {})
        timings["redact_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        clip.redacted_key = _redacted_mp4_key(clip_id)
        clip.pipeline_timings = timings
        clip.save(update_fields=["redacted_key", "pipeline_timings", "updated_at"])
        return clip_id
    except Exception as exc:
        _fail_clip(clip, exc)
        raise


@shared_task
def await_human_confirmation(clip_id: str) -> str:
    """Stage 5: Set `awaiting_confirmation` while holding `redaction_status=quarantined`."""
    clip = Clip.objects.get(pk=clip_id)
    timings = dict(clip.pipeline_timings or {})
    timings["total_ms"] = round(
        sum(float(timings.get(k, 0.0)) for k in ("extract_ms", "scrub_ms", "ocr_ms", "redact_ms")),
        2,
    )
    clip.pipeline_timings = timings
    if clip.is_quarantined:
        clip.pipeline_status = Clip.PipelineStatus.AWAITING_CONFIRMATION
    clip.save(update_fields=["pipeline_status", "pipeline_timings", "updated_at"])
    return clip_id


def enqueue_deid_pipeline(clip_id: str) -> None:
    """Dispatch the 5-stage Celery task chain for `clip_id`."""
    workflow = chain(
        extract_frames.s(clip_id),
        scrub_dicom_tags.s(),
        detect_burned_in_text.s(),
        apply_redaction.s(),
        await_human_confirmation.s(),
    )
    workflow.apply_async()


@shared_task
def purge_confirmed_raw_media() -> int:
    """Celery Beat task: purge `quarantine/raw/` and `quarantine/source/` for confirmed clips."""
    confirmed = Clip.objects.filter(
        redaction_status=Clip.RedactionStatus.CONFIRMED,
        raw_purged_at__isnull=True,
    )
    purged = 0
    for clip in confirmed:
        if clip.raw_key:
            delete_object(clip.raw_key)
        delete_object(_source_mp4_key(str(clip.id)))
        clip.raw_purged_at = timezone.now()
        clip.save(update_fields=["raw_purged_at", "updated_at"])
        purged += 1
    return purged
