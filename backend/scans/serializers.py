"""Clip serializers (never exposing internal S3 object keys directly)."""

from __future__ import annotations

from rest_framework import serializers

from .models import Clip


class ClipSerializer(serializers.ModelSerializer[Clip]):
    scan_type_code = serializers.CharField(source="scan_type.code", read_only=True)
    learner_username = serializers.CharField(source="learner.username", read_only=True)

    class Meta:
        model = Clip
        fields = (
            "id",
            "learner",
            "learner_username",
            "cohort",
            "scan_type",
            "scan_type_code",
            "assigned_reviewer",
            "original_filename",
            "media_format",
            "file_size_bytes",
            "duration_ms",
            "frame_count",
            "width",
            "height",
            "dicom_tags_scrubbed",
            "pipeline_status",
            "redaction_status",
            "pipeline_timings",
            "pipeline_error",
            "learner_notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "learner",
            "learner_username",
            "cohort",
            "assigned_reviewer",
            "scan_type_code",
            "dicom_tags_scrubbed",
            "pipeline_status",
            "redaction_status",
            "pipeline_timings",
            "pipeline_error",
            "created_at",
            "updated_at",
        )
