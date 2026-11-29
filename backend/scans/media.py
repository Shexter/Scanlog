"""FFmpeg video metadata probing, keyframe sampling, and black-box pixel redaction."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

# ponytail: one hard ceiling for every ffmpeg/ffprobe call; a hung decode must not pin a worker.
SUBPROCESS_TIMEOUT_S: float = 300

# Drop container tags (title, creation_time, device/encoder comments) and chapters from output.
_STRIP_METADATA = ["-map_metadata", "-1", "-map_chapters", "-1"]


def _run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        cmd, check=True, capture_output=True, timeout=SUBPROCESS_TIMEOUT_S, **kwargs
    )


def render_frames_to_mp4(frames: list[np.ndarray], out_path: Path, *, fps: int = 15) -> None:
    """Encode a list of `(H, W, 3)` uint8 RGB frames into a browser-ready H.264 MP4."""
    if not frames:
        raise ValueError("Cannot render empty frame sequence.")
    h, w, _ = frames[0].shape
    # H.264 yuv420p requires even width and height
    even_w = w if w % 2 == 0 else w - 1
    even_h = h if h % 2 == 0 else h - 1
    cropped = [np.ascontiguousarray(f[:even_h, :even_w, :3], dtype=np.uint8) for f in frames]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{even_w}x{even_h}",
        "-r",
        str(max(1, fps)),
        "-i",
        "-",
        "-an",
        "-vcodec",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "ultrafast",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    raw_stdin = b"".join(f.tobytes() for f in cropped)
    _run(cmd, input=raw_stdin)


def probe_video_metadata(video_path: Path) -> dict[str, int]:
    """Return `width`, `height`, `frame_count`, and `duration_ms` via `ffprobe`."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_frames",
        "-show_entries",
        "stream=width,height,nb_read_frames,duration",
        "-of",
        "json",
        str(video_path),
    ]
    proc = _run(cmd, text=True)
    info = json.loads(proc.stdout)
    stream = info["streams"][0]
    width = int(stream.get("width", 0))
    height = int(stream.get("height", 0))
    frame_count = int(stream.get("nb_read_frames") or 1)
    dur_raw = stream.get("duration")
    duration_ms = int(float(dur_raw) * 1000) if dur_raw is not None else max(100, frame_count * 66)
    return {
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "duration_ms": duration_ms,
    }


def extract_sampled_frames(video_path: Path, *, max_frames: int = 5) -> list[np.ndarray]:
    """Decode up to `max_frames` evenly spaced RGB keyframes (only those frames hit memory)."""
    meta = probe_video_metadata(video_path)
    w, h, total = meta["width"], meta["height"], meta["frame_count"]
    indices = sorted({int(i) for i in np.linspace(0, total - 1, num=min(total, max_frames))})
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(video_path),
        "-vf",
        f"select={select}",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    proc = _run(cmd)
    frame_bytes = w * h * 3
    got = len(proc.stdout) // frame_bytes
    if got == 0:
        raise ValueError("Decoded zero frames from video.")
    frames = np.frombuffer(proc.stdout[: got * frame_bytes], dtype=np.uint8).reshape((got, h, w, 3))
    return [frames[i].copy() for i in range(got)]


def burn_redaction_boxes_mp4(
    source_mp4: Path,
    out_mp4: Path,
    boxes: Sequence[Mapping[str, Any]],
) -> None:
    """Burn solid black rectangles across every frame of `source_mp4` into `out_mp4`."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if not boxes:
        # Remux (no re-encode) purely to strip container metadata.
        _run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(source_mp4), "-map", "0:v:0", "-c", "copy"]
            + _STRIP_METADATA
            + ["-movflags", "+faststart", str(out_mp4)]
        )
        return

    meta = probe_video_metadata(source_mp4)
    w, h = meta["width"], meta["height"]

    filters: list[str] = []
    for box in boxes:
        bx = max(0, min(w - 1, int(round(float(box["x"]) * w))))
        by = max(0, min(h - 1, int(round(float(box["y"]) * h))))
        bw = max(2, min(w - bx, int(round(float(box["width"]) * w))))
        bh = max(2, min(h - by, int(round(float(box["height"]) * h))))
        filters.append(f"drawbox=x={bx}:y={by}:w={bw}:h={bh}:color=black@1.0:t=fill")

    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(source_mp4),
        "-vf",
        ",".join(filters),
        *_STRIP_METADATA,
        "-an",
        "-vcodec",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "ultrafast",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    _run(cmd)
