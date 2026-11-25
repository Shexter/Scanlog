"""ScanType, Rubric, and CredentialingThreshold serializers."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import CredentialingThreshold, Rubric, RubricCriterion, ScanType


class RubricCriterionSerializer(serializers.ModelSerializer[RubricCriterion]):
    class Meta:
        model = RubricCriterion
        fields = ("id", "slug", "label", "description", "order")
        read_only_fields = ("id",)


class RubricSerializer(serializers.ModelSerializer[Rubric]):
    criteria = RubricCriterionSerializer(many=True, required=False)

    class Meta:
        model = Rubric
        fields = ("id", "title", "min_passing_score", "criteria", "updated_at")
        read_only_fields = ("id", "updated_at")


class CredentialingThresholdSerializer(serializers.ModelSerializer[CredentialingThreshold]):
    class Meta:
        model = CredentialingThreshold
        fields = (
            "id",
            "required_reviewed_scans",
            "is_illustrative_example",
            "disclaimer_note",
            "updated_at",
        )
        read_only_fields = ("id", "updated_at")


class ScanTypeSerializer(serializers.ModelSerializer[ScanType]):
    rubric = RubricSerializer(required=False)
    threshold = CredentialingThresholdSerializer(required=False)

    class Meta:
        model = ScanType
        fields = (
            "id",
            "code",
            "name",
            "description",
            "is_active",
            "rubric",
            "threshold",
            "created_at",
        )
        read_only_fields = ("id", "created_at")


class CredentialingProgressItemSerializer(serializers.Serializer[dict[str, Any]]):
    scan_type_id = serializers.UUIDField()
    scan_type_code = serializers.CharField()
    scan_type_name = serializers.CharField()
    required_reviewed_scans = serializers.IntegerField()
    is_illustrative_example = serializers.BooleanField()
    disclaimer_note = serializers.CharField()
    confirmed_passing_count = serializers.IntegerField()
    pending_count = serializers.IntegerField()
    needs_work_count = serializers.IntegerField()
    progress_pct = serializers.FloatField()
