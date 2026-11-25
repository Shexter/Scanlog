"""ScanType, Rubric, RubricCriterion, and CredentialingThreshold models."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class ScanType(models.Model):
    """Clinical POCUS application category (e.g. FAST, Lung, Cardiac, Ocular)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class Rubric(models.Model):
    """Scoring rubric (1–5 scale) configured per ScanType by a Program Director."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scan_type = models.OneToOneField(
        ScanType,
        on_delete=models.CASCADE,
        related_name="rubric",
    )
    title = models.CharField(max_length=128)
    min_passing_score = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal("3.00"),
        validators=[MinValueValidator(Decimal("1.00")), MaxValueValidator(Decimal("5.00"))],
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.title} (pass >= {self.min_passing_score})"


class RubricCriterion(models.Model):
    """Individual 1–5 scored criterion belonging to a Rubric."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rubric = models.ForeignKey(
        Rubric,
        on_delete=models.CASCADE,
        related_name="criteria",
    )
    slug = models.SlugField(max_length=64)
    label = models.CharField(max_length=128)
    description = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["order", "slug"]
        constraints = [
            models.UniqueConstraint(
                fields=["rubric", "slug"],
                name="uniq_criterion_slug_per_rubric",
            )
        ]

    def __str__(self) -> str:
        return f"{self.rubric.scan_type.code}:{self.slug}"


class CredentialingThreshold(models.Model):
    """Configurable target count of confirmed, rubric-passing Clips per ScanType."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scan_type = models.OneToOneField(
        ScanType,
        on_delete=models.CASCADE,
        related_name="threshold",
    )
    required_reviewed_scans = models.PositiveIntegerField(default=25)
    is_illustrative_example = models.BooleanField(default=True)
    disclaimer_note = models.CharField(
        max_length=255,
        default="Illustrative training example only — not official credentialing requirements.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.scan_type.code}: {self.required_reviewed_scans} scans (example)"
