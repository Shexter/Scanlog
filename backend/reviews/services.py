"""Explicit services for submitting rubric Reviews and threaded FeedbackNotes."""

from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.http import HttpRequest
from rest_framework.exceptions import ValidationError as DRFValidationError

from accounts.models import User
from audit.models import AuditEvent
from audit.services import record_audit_event
from scans.models import Clip

from .models import FeedbackNote, Review


@transaction.atomic
def submit_clip_review(
    *,
    clip: Clip,
    reviewer: User,
    scores: dict[str, int],
    overall_comment: str = "",
    request: HttpRequest | None = None,
) -> Review:
    """Validate criterion slugs against the ScanType Rubric, upsert Review, and audit."""
    try:
        rubric = clip.scan_type.rubric
        allowed_slugs = set(rubric.criteria.values_list("slug", flat=True))
    except ObjectDoesNotExist:
        allowed_slugs = set()

    if allowed_slugs:
        unknown = sorted(set(scores.keys()) - allowed_slugs)
        missing = sorted(allowed_slugs - set(scores.keys()))
        if unknown:
            raise DRFValidationError({"scores": f"Unknown rubric criteria: {', '.join(unknown)}."})
        if missing:
            raise DRFValidationError({"scores": f"Missing rubric criteria: {', '.join(missing)}."})

    review, _ = Review.objects.update_or_create(
        clip=clip,
        defaults={
            "reviewer": reviewer,
            "scores": scores,
            "overall_comment": overall_comment,
        },
    )
    record_audit_event(
        actor=reviewer,
        action=AuditEvent.Action.REVIEW_SUBMITTED,
        target_type="clip",
        target_id=str(clip.id),
        metadata={
            "review_id": str(review.id),
            "average_score": str(review.average_score),
            "is_passing": review.is_passing,
        },
        request=request,
    )
    return review


def create_feedback_note(
    *,
    clip: Clip,
    author: User,
    timestamp_ms: int,
    body: str,
    parent: FeedbackNote | None = None,
) -> FeedbackNote:
    """Create a root or reply FeedbackNote anchored to `timestamp_ms` on `clip`."""
    if parent is not None and parent.clip_id != clip.id:
        raise DRFValidationError({"parent": "Parent note must belong to the same clip."})
    note = FeedbackNote(
        clip=clip,
        author=author,
        parent=parent,
        timestamp_ms=timestamp_ms,
        body=body,
    )
    note.full_clean()
    note.save()
    return note
