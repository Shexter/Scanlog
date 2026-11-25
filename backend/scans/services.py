"""Explicit Clip visibility, routing, redaction management, and reassignment services."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DRFValidationError

from accounts.models import Cohort, User
from audit.models import AuditEvent
from audit.services import record_audit_event
from scans.models import Clip, RedactionBox


def visible_clips_for(user: User) -> QuerySet[Clip]:
    """Return the N+1-free base QuerySet of Clips `user` is permitted to see (ADR-0007)."""
    base = Clip.objects.select_related(
        "learner",
        "scan_type",
        "cohort",
        "assigned_reviewer",
        "review",
        "review__reviewer",
    ).prefetch_related("redaction_boxes")

    if not user.is_authenticated or not user.is_active:
        return base.none()

    if user.has_role_group(User.Role.PROGRAM_DIRECTOR):
        return base

    if user.has_role_group(User.Role.REVIEWER):
        return base.filter(assigned_reviewer=user)

    if user.has_role_group(User.Role.LEARNER):
        return base.filter(learner=user)

    return base.none()


def assign_least_loaded_reviewer(clip: Clip) -> User | None:
    """Assign the active Reviewer in the Clip's Cohort with the fewest open clips."""
    cohort: Cohort | None = clip.cohort
    if cohort is None:
        cohort = clip.learner.learner_cohorts.order_by("created_at").first()
        if cohort is not None:
            clip.cohort = cohort

    if cohort is None:
        return None

    candidate = (
        cohort.reviewers.filter(is_active=True, role=User.Role.REVIEWER)
        .annotate(
            open_queue_count=Count(
                "assigned_clips",
                filter=Q(assigned_clips__review__isnull=True),
            )
        )
        .order_by("open_queue_count", "username")
        .first()
    )
    if candidate is not None:
        clip.assigned_reviewer = candidate
        clip.save(update_fields=["cohort", "assigned_reviewer", "updated_at"])
    elif clip.cohort_id is not None:
        clip.save(update_fields=["cohort", "updated_at"])
    return candidate


@transaction.atomic
def create_clip_submission(
    *,
    learner: User,
    validated_data: dict[str, Any],
    request: HttpRequest | None = None,
) -> Clip:
    """Persist a new quarantined Clip, auto-assign a Cohort Reviewer, and record audit."""
    clip = Clip.objects.create(learner=learner, **validated_data)
    assign_least_loaded_reviewer(clip)
    record_audit_event(
        actor=learner,
        action=AuditEvent.Action.CLIP_UPLOADED,
        target_type="clip",
        target_id=str(clip.id),
        metadata={
            "scan_type": clip.scan_type.code,
            "media_format": clip.media_format,
            "original_filename": clip.original_filename,
        },
        request=request,
    )
    return clip


@transaction.atomic
def replace_redaction_boxes(
    *,
    clip: Clip,
    actor: User,
    boxes_data: list[dict[str, Any]],
    request: HttpRequest | None = None,
) -> Clip:
    """Replace `clip.redaction_boxes` while quarantined and record `redaction.updated`."""
    if not clip.is_quarantined and not actor.has_role_group(User.Role.PROGRAM_DIRECTOR):
        raise DRFValidationError("Cannot modify redaction boxes after confirmation.")

    clip.redaction_boxes.all().delete()
    new_boxes: list[RedactionBox] = []
    for item in boxes_data:
        box = RedactionBox(
            clip=clip,
            x=item["x"],
            y=item["y"],
            width=item["width"],
            height=item["height"],
            source=item.get("source", RedactionBox.Source.MANUAL),
            confidence=item.get("confidence", 1.0),
        )
        box.full_clean()
        new_boxes.append(box)
    RedactionBox.objects.bulk_create(new_boxes)

    record_audit_event(
        actor=actor,
        action=AuditEvent.Action.REDACTION_UPDATED,
        target_type="clip",
        target_id=str(clip.id),
        metadata={"box_count": len(new_boxes)},
        request=request,
    )
    return clip


@transaction.atomic
def confirm_clip_redaction(
    *,
    clip: Clip,
    actor: User,
    request: HttpRequest | None = None,
) -> Clip:
    """Confirm clip redaction, releasing it from quarantine (`ADR-0004`)."""
    clip.redaction_status = Clip.RedactionStatus.CONFIRMED
    clip.pipeline_status = Clip.PipelineStatus.CONFIRMED
    clip.redaction_confirmed_by = actor
    clip.redaction_confirmed_at = timezone.now()
    clip.save(
        update_fields=[
            "redaction_status",
            "pipeline_status",
            "redaction_confirmed_by",
            "redaction_confirmed_at",
            "updated_at",
        ]
    )
    record_audit_event(
        actor=actor,
        action=AuditEvent.Action.REDACTION_CONFIRMED,
        target_type="clip",
        target_id=str(clip.id),
        metadata={"box_count": clip.redaction_boxes.count()},
        request=request,
    )
    return clip


@transaction.atomic
def reassign_clip_reviewer(
    *,
    clip: Clip,
    director: User,
    new_reviewer: User,
    request: HttpRequest | None = None,
) -> Clip:
    """Reassign a Clip to a different active Reviewer and record `clip.reassigned`."""
    if not new_reviewer.has_role_group(User.Role.REVIEWER):
        raise DRFValidationError({"reviewer_id": "Target user must be an active Reviewer."})
    previous_id = str(clip.assigned_reviewer_id) if clip.assigned_reviewer_id else None
    clip.assigned_reviewer = new_reviewer
    clip.save(update_fields=["assigned_reviewer", "updated_at"])
    record_audit_event(
        actor=director,
        action=AuditEvent.Action.CLIP_REASSIGNED,
        target_type="clip",
        target_id=str(clip.id),
        metadata={"previous_reviewer_id": previous_id, "new_reviewer_id": str(new_reviewer.id)},
        request=request,
    )
    return clip
