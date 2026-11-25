"""Review and threaded FeedbackNote serializers."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import FeedbackNote, Review


class ReviewSummarySerializer(serializers.ModelSerializer[Review]):
    reviewer_username = serializers.CharField(source="reviewer.username", read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "reviewer",
            "reviewer_username",
            "scores",
            "average_score",
            "is_passing",
            "overall_comment",
            "submitted_at",
            "updated_at",
        )
        read_only_fields = fields


class ReviewSubmissionSerializer(serializers.Serializer[dict[str, Any]]):
    scores = serializers.DictField(child=serializers.IntegerField(min_value=1, max_value=5))
    overall_comment = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_scores(self, value: dict[str, int]) -> dict[str, int]:
        if not value:
            raise serializers.ValidationError("At least one criterion score is required.")
        return value


class FeedbackReplySerializer(serializers.ModelSerializer[FeedbackNote]):
    author_username = serializers.CharField(source="author.username", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)

    class Meta:
        model = FeedbackNote
        fields = (
            "id",
            "author",
            "author_username",
            "author_role",
            "parent",
            "timestamp_ms",
            "body",
            "created_at",
        )
        read_only_fields = fields


class FeedbackNoteSerializer(serializers.ModelSerializer[FeedbackNote]):
    author_username = serializers.CharField(source="author.username", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)
    replies = FeedbackReplySerializer(many=True, read_only=True)

    class Meta:
        model = FeedbackNote
        fields = (
            "id",
            "clip",
            "author",
            "author_username",
            "author_role",
            "parent",
            "timestamp_ms",
            "body",
            "replies",
            "created_at",
        )
        read_only_fields = (
            "id",
            "clip",
            "author",
            "author_username",
            "author_role",
            "replies",
            "created_at",
        )
