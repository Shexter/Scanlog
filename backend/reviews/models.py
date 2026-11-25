"""QA Review rubric evaluation and timestamp-pinned threaded FeedbackNote models."""

from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models


class Review(models.Model):
    """Reviewer evaluation of a Clip against its ScanType Rubric."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clip = models.OneToOneField(
        "scans.Clip",
        on_delete=models.CASCADE,
        related_name="review",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_reviews",
    )
    scores = models.JSONField(default=dict)
    average_score = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    is_passing = models.BooleanField(default=False, db_index=True)
    overall_comment = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def evaluate_against_rubric(self) -> None:
        """Compute `average_score` and `is_passing` deterministically from `self.scores`."""
        if not self.scores:
            self.average_score = Decimal("0.00")
            self.is_passing = False
            return

        values: list[int] = []
        for slug, raw_val in self.scores.items():
            if not isinstance(raw_val, int) or isinstance(raw_val, bool) or not (1 <= raw_val <= 5):
                raise ValidationError({f"scores.{slug}": "Criterion scores must be integers 1..5."})
            values.append(raw_val)

        avg = (Decimal(sum(values)) / Decimal(len(values))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        self.average_score = avg

        try:
            min_score = self.clip.scan_type.rubric.min_passing_score
        except ObjectDoesNotExist:
            min_score = Decimal("3.00")

        self.is_passing = avg >= min_score

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.evaluate_against_rubric()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        verdict = "pass" if self.is_passing else "needs-work"
        return f"Review on {self.clip_id}: {self.average_score} ({verdict})"


class FeedbackNote(models.Model):
    """Threaded QA comment anchored to a millisecond timestamp on a Clip."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clip = models.ForeignKey(
        "scans.Clip",
        on_delete=models.CASCADE,
        related_name="feedback_notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="feedback_notes",
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="replies",
    )
    timestamp_ms = models.PositiveIntegerField(default=0)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["timestamp_ms", "created_at"]

    def clean(self) -> None:
        if self.parent_id is not None and self.parent and self.parent.clip_id != self.clip_id:
            raise ValidationError({"parent": "Reply must belong to the same Clip as parent note."})

    def __str__(self) -> str:
        return f"Note @{self.timestamp_ms}ms by {self.author_id}"
