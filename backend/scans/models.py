"""Clip and PHI-free RedactionBox models (ADR-0004, ADR-0008)."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Clip(models.Model):
    """Single uploaded ultrasound cine loop or DICOM asset tagged with one ScanType."""

    class MediaFormat(models.TextChoices):
        MP4 = "mp4", "MP4 Video"
        DICOM = "dicom", "DICOM"

    class PipelineStatus(models.TextChoices):
        QUEUED = "queued", "Queued"
        EXTRACTING = "extracting", "Extracting Frames"
        SCRUBBING = "scrubbing", "Scrubbing DICOM Tags"
        DETECTING_OCR = "detecting_ocr", "Detecting Burned-in Text"
        APPLYING_REDACTION = "applying_redaction", "Applying Redaction"
        AWAITING_CONFIRMATION = "awaiting_confirmation", "Awaiting Human Confirmation"
        CONFIRMED = "confirmed", "Confirmed"
        FAILED = "failed", "Failed"

    class RedactionStatus(models.TextChoices):
        QUARANTINED = "quarantined", "Quarantined"
        CONFIRMED = "confirmed", "Confirmed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    learner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="uploaded_clips",
    )
    cohort = models.ForeignKey(
        "accounts.Cohort",
        on_delete=models.PROTECT,
        related_name="clips",
        null=True,
        blank=True,
    )
    scan_type = models.ForeignKey(
        "credentialing.ScanType",
        on_delete=models.PROTECT,
        related_name="clips",
    )
    assigned_reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_clips",
    )

    original_filename = models.CharField(max_length=255)
    media_format = models.CharField(max_length=16, choices=MediaFormat.choices)
    file_size_bytes = models.PositiveBigIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    frame_count = models.PositiveIntegerField(default=0)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)

    raw_key = models.CharField(max_length=512, blank=True)
    redacted_key = models.CharField(max_length=512, blank=True)
    raw_purged_at = models.DateTimeField(null=True, blank=True)
    dicom_tags_scrubbed = models.BooleanField(default=False)
    # Set when post-redaction OCR still reads text in the burned output (possible PHI leak).
    residual_text_detected = models.BooleanField(default=False)

    pipeline_status = models.CharField(
        max_length=32,
        choices=PipelineStatus.choices,
        default=PipelineStatus.QUEUED,
        db_index=True,
    )
    redaction_status = models.CharField(
        max_length=24,
        choices=RedactionStatus.choices,
        default=RedactionStatus.QUARANTINED,
        db_index=True,
    )
    pipeline_timings = models.JSONField(default=dict, blank=True)
    pipeline_error = models.TextField(blank=True)

    redaction_confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_clips",
    )
    redaction_confirmed_at = models.DateTimeField(null=True, blank=True)
    learner_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["learner", "scan_type", "redaction_status"]),
            models.Index(fields=["assigned_reviewer", "redaction_status"]),
        ]

    @property
    def is_quarantined(self) -> bool:
        return self.redaction_status != self.RedactionStatus.CONFIRMED

    @property
    def counts_toward_credentialing(self) -> bool:
        """True iff redaction is human-confirmed AND the Clip's Review meets Rubric criteria."""
        if self.is_quarantined:
            return False
        # LEARN: Unlike SQLAlchemy's Session identity map, Django ORM caches related
        # objects per-instance; querying by PK avoids stale reverse OneToOne caches.
        from reviews.models import Review

        return Review.objects.filter(clip_id=self.pk, is_passing=True).exists()

    def __str__(self) -> str:
        return f"Clip {self.id} ({self.scan_type.code}, {self.redaction_status})"


class RedactionBox(models.Model):
    """Normalized [0.0, 1.0] pixel redaction region; never stores OCR'd PHI strings."""

    class Source(models.TextChoices):
        OCR = "ocr", "Automated OCR"
        MANUAL = "manual", "Manual Reviewer Box"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clip = models.ForeignKey(
        Clip,
        on_delete=models.CASCADE,
        related_name="redaction_boxes",
    )
    x = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    y = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    width = models.FloatField(validators=[MinValueValidator(0.001), MaxValueValidator(1.0)])
    height = models.FloatField(validators=[MinValueValidator(0.001), MaxValueValidator(1.0)])
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.OCR)
    confidence = models.FloatField(
        default=1.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.source} box ({self.x:.2f},{self.y:.2f},{self.width:.2f},{self.height:.2f})"
