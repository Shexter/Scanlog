"""Clip and RedactionBox serializers (never exposing internal S3 object keys directly)."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from reviews.serializers import ReviewSummarySerializer

from .models import Clip, RedactionBox
from .validators import validate_uploaded_clip_file


class RedactionBoxSerializer(serializers.ModelSerializer[RedactionBox]):
    class Meta:
        model = RedactionBox
        fields = ("id", "x", "y", "width", "height", "source", "confidence", "created_at")
        read_only_fields = ("id", "created_at")


class RedactionBoxUpdateSerializer(serializers.Serializer[dict[str, Any]]):
    boxes = RedactionBoxSerializer(many=True)


class ReassignClipSerializer(serializers.Serializer[dict[str, Any]]):
    reviewer_id = serializers.UUIDField()


class ClipStreamUrlsSerializer(serializers.Serializer[dict[str, Any]]):
    redacted_url = serializers.CharField(allow_null=True)
    raw_source_url = serializers.CharField(allow_null=True)
    expires_in = serializers.IntegerField()


class ClipSerializer(serializers.ModelSerializer[Clip]):
    file = serializers.FileField(write_only=True, required=False)
    original_filename = serializers.CharField(max_length=255, required=False)
    scan_type_code = serializers.CharField(source="scan_type.code", read_only=True)
    scan_type_name = serializers.CharField(source="scan_type.name", read_only=True)
    learner_username = serializers.CharField(source="learner.username", read_only=True)
    assigned_reviewer_username = serializers.SerializerMethodField()
    redaction_boxes = RedactionBoxSerializer(many=True, read_only=True)
    review = ReviewSummarySerializer(read_only=True)

    class Meta:
        model = Clip
        fields = (
            "id",
            "learner",
            "learner_username",
            "cohort",
            "scan_type",
            "scan_type_code",
            "scan_type_name",
            "assigned_reviewer",
            "assigned_reviewer_username",
            "original_filename",
            "file",
            "media_format",
            "file_size_bytes",
            "duration_ms",
            "frame_count",
            "width",
            "height",
            "dicom_tags_scrubbed",
            "residual_text_detected",
            "pipeline_status",
            "redaction_status",
            "pipeline_timings",
            "pipeline_error",
            "redaction_confirmed_by",
            "redaction_confirmed_at",
            "learner_notes",
            "redaction_boxes",
            "review",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "learner",
            "learner_username",
            "cohort",
            "assigned_reviewer",
            "assigned_reviewer_username",
            "scan_type_code",
            "scan_type_name",
            "dicom_tags_scrubbed",
            "residual_text_detected",
            "pipeline_status",
            "redaction_status",
            "pipeline_timings",
            "pipeline_error",
            "redaction_confirmed_by",
            "redaction_confirmed_at",
            "redaction_boxes",
            "review",
            "created_at",
            "updated_at",
        )

    def get_assigned_reviewer_username(self, obj: Clip) -> str | None:
        return obj.assigned_reviewer.username if obj.assigned_reviewer is not None else None

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        uploaded_file = attrs.get("file")
        if uploaded_file is not None:
            media_format = str(attrs.get("media_format") or Clip.MediaFormat.MP4)
            validate_uploaded_clip_file(uploaded_file, media_format)
        return attrs
