"""Append-only immutable AuditEvent model and QuerySet."""

from __future__ import annotations

import uuid
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AuditEventQuerySet(models.QuerySet["AuditEvent"]):
    """Block bulk UPDATE and DELETE operations on append-only audit records."""

    def update(self, **kwargs: Any) -> int:
        raise ValidationError("AuditEvent records are append-only and cannot be updated.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ValidationError("AuditEvent records are append-only and cannot be deleted.")


class AuditEvent(models.Model):
    """Immutable record of security- and compliance-relevant actions in ScanLog."""

    class Action(models.TextChoices):
        CLIP_UPLOADED = "clip.uploaded", "Clip Uploaded"
        CLIP_VIEWED = "clip.viewed", "Clip Viewed"
        REDACTION_UPDATED = "redaction.updated", "Redaction Updated"
        REDACTION_CONFIRMED = "redaction.confirmed", "Redaction Confirmed"
        REVIEW_SUBMITTED = "review.submitted", "Review Submitted"
        CLIP_REASSIGNED = "clip.reassigned", "Clip Reassigned"
        LOGBOOK_EXPORTED = "logbook.exported", "Logbook Exported"
        THRESHOLD_UPDATED = "threshold.updated", "Threshold Updated"
        USER_AUTHENTICATED = "user.authenticated", "User Authenticated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField(max_length=64, choices=Action.choices, db_index=True)
    target_type = models.CharField(max_length=64, db_index=True)
    target_id = models.CharField(max_length=64, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "-created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        # LEARN: self._state.adding is True only on initial INSERT; blocking False
        # prevents mutating persisted audit rows through instance.save().
        if not self._state.adding:
            raise ValidationError("AuditEvent records are append-only and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("AuditEvent records are append-only and cannot be deleted.")

    def __str__(self) -> str:
        return f"{self.action} on {self.target_type}:{self.target_id}"
