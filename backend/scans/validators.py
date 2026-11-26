"""Binary magic-byte and size validation for uploaded ultrasound media."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from rest_framework import serializers

from .models import Clip


def validate_uploaded_clip_file(uploaded_file: Any, media_format: str) -> None:
    """Reject oversized uploads or spoofed file extensions before storing or queueing tasks.

    Rewinds ``uploaded_file.seek(0)`` immediately after inspecting the first 132 bytes so
    downstream storage writers still receive the complete binary stream.
    """
    max_bytes = int(getattr(settings, "MAX_UPLOAD_BYTES", 100 * 1024 * 1024))
    size = getattr(uploaded_file, "size", None)
    if size is not None and int(size) > max_bytes:
        raise serializers.ValidationError(
            {"file": f"Uploaded file exceeds maximum allowed size ({max_bytes} bytes)."}
        )

    header: bytes = uploaded_file.read(132)
    uploaded_file.seek(0)

    if media_format == Clip.MediaFormat.MP4:
        # ISO Base Media File Format (MP4 / M4V / MOV) stores box type 'ftyp' at bytes 4..8.
        if len(header) < 12 or header[4:8] != b"ftyp":
            raise serializers.ValidationError(
                {"file": "Uploaded file lacks a valid ISO-BMFF MP4 'ftyp' header."}
            )
    elif media_format == Clip.MediaFormat.DICOM:
        # DICOM PS3.10 File Meta Information stores 128-byte preamble + 'DICM' at bytes 128..132.
        if len(header) < 132 or header[128:132] != b"DICM":
            raise serializers.ValidationError(
                {"file": "Uploaded file lacks a valid DICOM PS3.10 'DICM' signature at byte 128."}
            )
